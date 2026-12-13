"""Drive stages until the next human/agent decision; never author scientific content."""
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

from . import COMPONENT
from . import adapters as a
from . import incremental
from .state import (JobError, read, write, sha, digest, dependency, checkpoint, valid_record,
                    locked, save, locate, home, confined, snapshot, code_hash, resources)
from .state import validate_job
from .requests import (SOURCE_KINDS, presentation_type as normalize_presentation_type, prompt_request,
                       request_identity, resolve_page_mode, slide_count as validate_slide_count)
from .telemetry import emit, span

TABLE = read(Path(__file__).with_name('stages.json'))
STAGES = TABLE['stages']
BY_ARTIFACT = {s['artifact']: s for s in STAGES if 'artifact' in s}
NAMES = [s['id'] for s in STAGES]
MAX_REPAIR_ATTEMPTS = 5


def design_complete(job):
    path = Path(job['request']['out_dir'])/'work/deck_ir.json'
    if not path.is_file():
        return False
    from deck_compiler.visual_planner import pending_design
    try:
        work = path.parent
        design = a.load_design(work)
        a.check_ir(read(path), supplement=job['request'].get('supplement', 'off'), design=design,
                   slide_count=job['request'].get('slide_count'))
        pending = pending_design(read(path))
        return not pending['academic_design_required'] and not pending['slide_ids']
    except (ValueError, KeyError, TypeError):
        return False


def current(job):
    previous = []
    mode = job['request'].get('page_mode', 'deck_ir')
    code = code_hash()
    source_inputs = None
    if job['request']['source_kind'] != 'topic':
        source_inputs = resources(job['request']['source'])
        for path in job['request'].get('supplementary_paths', []):
            source_inputs.update(resources(path))
    for stage in STAGES:
        if job['request']['source_kind'] not in stage.get('sources', [job['request']['source_kind']]):
            continue
        if stage.get('skip_if') == 'deck_ir_mode' and mode != 'page_scene':
            continue
        if stage.get('skip_if') == 'page_scene_mode' and mode == 'page_scene':
            continue
        if stage.get('skip_if') == 'design_complete' and (mode == 'page_scene' or design_complete(job)):
            continue
        if stage.get('skip_if') == 'legacy_story':
            path = Path(job['request']['out_dir'])/'work/story_plan.json'
            if path.is_file() and (read(path).get('content_contract') or {}).get('version') != '2.0':
                continue
        if stage.get('skip_if') == 'legacy_page_design':
            path = Path(job['request']['out_dir'])/'work/page_design.json'
            if path.is_file() and read(path).get('schema_version') not in ('1.2', '1.3'):
                continue
        upstream = dependency(job, previous, code=code, source_inputs=source_inputs)
        if stage['kind'] == 'input':
            values = job['request'] if stage['id'] == 'intake' else job.get('inputs', {})
            if not all(values.get(key) for key in stage['requires']):
                return stage, upstream
            previous.append({'input': stage['id'], 'values': values})
        elif stage['kind'] == 'terminal':
            return stage, upstream
        else:
            record = job['checkpoints'].get(stage['id'])
            if not valid_record(record, upstream):
                return stage, upstream
            previous.append(record)
    raise JobError('JOB_STATE_INVALID', 'No terminal stage')


def invalidate(job, stage_id):
    for name in NAMES[NAMES.index(stage_id):]:
        job['checkpoints'].pop(name, None)
    job.pop('last_error', None)


def prepare_next(job, stage):
    """Only advance may materialize prompts; status/envelope are read-only."""
    work = Path(job['request']['out_dir'])/'work'
    if stage.get('prepare'):
        with span(work.parent, job_id=job['job_id'], stage=stage['id'], operation='prepare'):
            a.execute(stage['prepare'], job)
    elif stage['id'] == 'deck_ir' and (work/'page_design.json').is_file():
        with span(work.parent, job_id=job['job_id'], stage=stage['id'], operation='prepare'):
            a.finalize_design(work)


def envelope(job, stage, failure=None, detail='summary', upstream=None):
    out = Path(job['request']['out_dir'])
    work = out/'work'
    topic = job['request']['source_kind'] in ('topic', 'pptx')
    sid, kind = stage['id'], stage['kind']
    action = {'type': 'none', 'reason': 'ADVANCE_REQUIRED', 'tool': 'totalpipe_advance'}
    status = 'running'
    if kind == 'input':
        status = 'waiting_agent'
        action = {'type': 'provide_input', 'reason': 'MODEL_SELECTION_REQUIRED',
                  'fields': [{'name': 'model', 'type': 'string'},
                             {'name': 'reasoning_effort', 'enum': ['high', 'xhigh', 'max', 'ultra']},
                             {'name': 'selected_by_user', 'const': True}],
                  'note': 'Use the user’s explicit current or earlier model choice; never select silently.'}
    if kind == 'agent':
        status = 'waiting_agent'
        artifact = stage['artifact']
        prompt = {'story': work/'story_prompt.json', 'page_design': work/'page_design_prompt.json',
                  'scientific_review': work/'scientific_review_prompt.json',
                  'page_review': work/'page_design_review_prompt.json',
                  'page_scene': work/'page_scene_prompt.json',
                  'deck_ir': work/'ir_prompt.json',
                  'visual_design': work/'visual_prompt.json'}.get(sid)
        if sid == 'deck_ir' and (work/'page_design.json').is_file():
            prompt = work/'ir_prompt_designed.json'
        action = {'type': 'invoke_subagent' if sid == 'story' else 'author_artifact',
            'reason': 'STORY_PLANNING_REQUIRED' if sid == 'story' else artifact.upper()+'_REQUIRED',
            'artifact_kind': artifact, 'expected_output': str(work/(artifact+'.json')),
            'instructions_ref': stage['instructions_ref'], 'max_attempts': stage['max_attempts'],
            'instructions_path': str(COMPONENT/TABLE['instructions'][stage['instructions_ref']].split('#')[0])
                                 if sid in ('story', 'queries') else str(prompt),
            **({'instructions_anchor': TABLE['instructions'][stage['instructions_ref']].split('#', 1)[1]}
               if '#' in TABLE['instructions'][stage['instructions_ref']] else {}),
            **({'input_path': str(prompt)} if prompt else {}),
            **({'schema_path': str(Path(__file__).parent/'schemas/queries.schema.json')} if sid == 'queries' else {}),
            **({'required_capability': 'independent_subagent', 'delegation': job['inputs']} if sid == 'story' else {})}
        if sid == 'page_scene':
            action.update({'reason': 'PAGE_SCENE_REQUIRED',
                           'schema_path': str(Path(__file__).parent/'schemas/page-scene.schema.json'),
                           'instructions_path': str(work/'page_scene_task.md'),
                           'input_path': str(work/'page_scene_prompt.json'),
                           'note': ('Implement the topic design as editable native boxes. Refine copy as needed.'
                                    if topic else 'Implement the approved page design as explicit native boxes. '
                                    'Preview selected pages natively before acceptance; never paraphrase approved copy.')})
        if sid == 'page_design':
            # Paper design is delegated; a topic author can work directly or opt into delegation.
            task = work/'page_design_task.md'
            delegated = not topic or bool(job.get('inputs'))
            action.update({'type': 'invoke_subagent' if delegated else 'author_artifact',
                           'reason': 'PAGE_DESIGN_DELEGATION_REQUIRED' if delegated else 'TOPIC_PAGE_DESIGN_REQUIRED',
                           **({'required_capability': 'independent_subagent'} if delegated else {}),
                           **({'delegation': job['inputs']} if topic and delegated else {}),
                           'input_path': str(prompt) if prompt else None,
                           'schema_path': read(prompt).get('schema_path', str(COMPONENT/'schemas/page-design.schema.json')) if prompt and prompt.is_file() else str(COMPONENT/'schemas/page-design.schema.json'),
                           'instructions_path': str(task) if task.is_file() else str(prompt)})
            if job['request'].get('page_mode', 'deck_ir') == 'deck_ir':
                from .ir_pages import MAX_IR_SUBAGENTS
                action['co_design'] = {
                    'enabled': True,
                    'merged_with': 'deck_ir',
                    'live_preview_enabled': True,
                    'draft_pages_dir': str(work/'pages'),
                    'deck_ir_schema_path': str(COMPONENT/'schemas/deck-ir.schema.json'),
                    'syntax_reference_path': str(COMPONENT/'docs/deck-ir-syntax-reference.md'),
                    'ir_prompt_path': str(work/'ir_prompt.json'),
                    'max_ir_subagents': MAX_IR_SUBAGENTS,
                    'note': 'You may author and live-debug single-page Deck IR drafts in work/pages/<id>.json '
                            'using advance(preview=...) while designing; read syntax_reference_path instead of '
                            'browsing compiler source code, while still consulting example_lookup. Pre-debugged drafts carry directly into deck_ir.',
                }
        if sid == 'queries' and (work/'ocr_result.json').is_file():
            try:
                ocr = read(work/'ocr_result.json')
                if ocr.get('markdown_path'):
                    action['ocr_markdown_path'] = ocr['markdown_path']
                    action['ocr_result_path'] = str(work/'ocr_result.json')
                    action['outline'] = (ocr.get('outline') or [])[:40]
            except (OSError, ValueError, KeyError, TypeError):
                pass
        if sid == 'page_review':
            from .content_review import SCHEMA
            action.update({'schema_path': str(SCHEMA), 'instructions_path': str(work/'page_design_review_task.md'),
                           'reason': 'ACTUAL_SOURCE_COPY_REVIEW_REQUIRED',
                           'note': 'The orchestrator must actually review source/copy; never auto-attest or reuse the designer\'s self-review.'})
        if sid == 'scientific_review':
            from .science_review import SCHEMA
            action.update({'schema_path': str(SCHEMA), 'instructions_path': str(work/'scientific_review_task.md'),
                           'reason': 'ACTUAL_SCIENTIFIC_SOURCE_REVIEW_REQUIRED',
                           'note': 'Actually audit atomicity and missing scientific prerequisites against paper and SI before page design; no auto-pass.'})
        if sid == 'story' and prompt and prompt.is_file() and read(prompt).get('schema_path'):
            action['schema_path'] = read(prompt)['schema_path']
        if sid == 'deck_ir':
            action['syntax_reference_path'] = str(COMPONENT/'docs/deck-ir-syntax-reference.md')
            from .ir_pages import descriptor
            paging = descriptor(job, upstream if upstream is not None else current(job)[1])
            if paging:
                action['page_authoring'] = paging
        if job.get('revision') and artifact in incremental.ARTIFACTS:
            partial = incremental.descriptor(job, artifact, upstream or current(job)[1])
            if partial:
                action['incremental'] = partial
        if prompt and not prompt.is_file() and (stage.get('prepare') or sid == 'deck_ir'):
            status = 'running'
            action = {'type': 'none', 'reason': 'ADVANCE_REQUIRED', 'tool': 'totalpipe_advance'}
    if kind == 'terminal':
        status = 'candidate_ready'
        action = {'type': 'none', 'reason': 'CANDIDATE_READY', 'candidate': str(out/'build/candidate.pptx'),
                  'promotion': {'available': False, 'reason': 'FINAL_PROMOTION_IS_CLI_ONLY'}}
    issues = []
    if failure:
        target_stage = next((s for s in STAGES if s['id'] == failure.target), stage)
        status = 'blocked'
        action = {'type': failure.action, 'reason': failure.code, 'remedy': a.redact(str(failure)),
                  'target_stage': failure.target or sid,
                  'feedback_path': failure.log or str(work/'evidence_feedback.json' if failure.code == 'EVIDENCE_NOT_READY'
                                                      else out/'build/layout_feedback.json'),
                  'constraints': (['Keep pages readable, editable and within the slide canvas.'] if topic else
                                  ['Preserve complete scientific terms, figures, equations and font floors.'])}
        action['max_attempts'] = target_stage.get('max_attempts', 1)
        if failure.action == 'author_artifact':
            target = next((s for s in STAGES if s['id'] == failure.target), stage)
            action.update({k: v for k, v in envelope(job, target)['next_action'].items()
                           if k not in ('type', 'reason')})
        if failure.action == 'review_required':
            action['qa_report'] = str(out/'build/qa_report.json')
        issues = [{'code': failure.code, 'severity': 'FAIL', 'message': a.redact(str(failure)),
                   **({'path': failure.log} if failure.log else {})}]
    qa_path = out/'build/qa_report.json'
    qa = None
    if kind == 'terminal' and qa_path.is_file():
        from deck_compiler.qa_review import show_qa
        try:
            qa = show_qa(out/'build', include_acked=True)
        except (OSError, ValueError) as error:
            try:
                from .native_acceptance import _candidate
                qa = _candidate(out/'build')
                if not qa.get('native_evidence_stale'):
                    raise ValueError(str(error))
            except (OSError, ValueError, KeyError, TypeError):
                return error_envelope(JobError('QA_STATE_INVALID', str(error), 'Repair the candidate review records or rebuild.'), job['job_id'])
            status = 'blocked'
            action = {'type': 'resolve_dependency', 'reason': 'NATIVE_EVIDENCE_STALE',
                      'remedy': 'The candidate is intact but native evidence is missing or changed. '
                                'Use advance.native operation=render with current hashes to regenerate it without rebuilding PPTX.'}
        if qa['counts']['FAIL'] and not failure:
            status = 'blocked'
            action = {'type': 'review_required', 'reason': 'NATIVE_QA_FAILED',
                      'qa_report': str(qa_path), 'feedback_path': str(out/'build/layout_feedback.json'),
                      'remedy': 'Read the FAIL findings. If every FAIL is native-visual, correct the PDF and retry '
                                'native render with force=true or ingest. Other failures require canonical IR repair. '
                                'Do not acknowledge FAIL.'}
    artifacts = [{'stage': name, 'path': path, 'sha256': hashed}
                 for name, record in job['checkpoints'].items() for path, hashed in record['files'].items()]
    repair_info = None
    native_info = None
    if job['request'].get('page_mode', 'deck_ir') == 'deck_ir' and sid in ('deck_ir', 'build', 'candidate_ready'):
        try:
            from .repair import descriptor
            repair_info = descriptor(out)
        except (OSError, ValueError, KeyError, TypeError):
            pass  # Invalid/incomplete IR still has its ordinary full-authoring action.
    preview_info = None
    if (job['request'].get('page_mode', 'deck_ir') == 'deck_ir'
            and sid in ('page_design', 'page_review', 'deck_ir', 'design', 'visual_design', 'build', 'candidate_ready')):
        from .ir_preview import descriptor
        preview_info = descriptor()
    evidence_info = None
    if not topic and sid in ('story', 'scientific_review', 'page_design', 'page_review') and (work/'evidence_pointer.json').is_file():
        evidence_info = {
            'tool': 'totalpipe_advance',
            'argument': 'evidence_query',
            'schema_path': str(Path(__file__).parent/'schemas/evidence-query.schema.json'),
            'operations': ['search', 'outline', 'read_lines'],
            'note': 'Query evidence_registry (exact EV IDs), full source Markdown, and paired SI without mutating job state.',
        }
    figure_crop_info = None
    if not topic and sid in ('page_design', 'page_review', 'deck_ir', 'page_scene') and (work/'evidence_pointer.json').is_file():
        figure_crop_info = {
            'tool': 'totalpipe_advance',
            'argument': 'figure_crop',
            'schema_path': str(Path(__file__).parent/'schemas/figure-crop.schema.json'),
            'operations': ['inspect', 'crop'],
            'note': 'Inspect multi-panel figures with a 100px coordinate ruler or extract lossless crops certified by crops.verified_source().',
        }
    if kind == 'terminal':
        try:
            from .native_acceptance import descriptor
            native_info = descriptor(out, qa=qa)
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return {'job_id': job['job_id'], 'status': status, 'stage': sid,
            'stage_index': NAMES.index(sid)+1, 'stage_total': len(STAGES), 'next_action': action,
            'out_dir': str(out), 'state_path': str(out/'.totalpipe/job.json'),
            'events_path': str(out/'logs/events.jsonl'),
            **({'repair': repair_info} if repair_info else {}),
            **({'ir_preview': preview_info} if preview_info else {}),
            **({'evidence_lookup': evidence_info} if evidence_info else {}),
            **({'figure_crop_tool': figure_crop_info} if figure_crop_info else {}),
            **({'last_repair': job['last_repair']} if job.get('last_repair') else {}),
            **({'native': native_info} if native_info else {}),
            **({'last_native': job['last_native']} if job.get('last_native') else {}),
            **({'request': job['request'], 'artifacts': artifacts} if detail == 'full' else
               {'artifacts_summary': {'references': len(artifacts),
                                      'unique_files': len({item['path'] for item in artifacts}),
                                      'stages': list(job['checkpoints'])}}),
            'issues': issues, 'blocking': bool(failure) or status == 'blocked', 'retry': {'safe': False if failure else True,
            'max': (target_stage if failure else stage).get('max_attempts', 1)},
            **({'qa': {'counts': qa['counts'], 'unacked_count': qa.get('unacked_count', qa['counts']['REVIEW'])},
                'candidate': str(out/'build/candidate.pptx')} if qa else {})}


def error_envelope(error, job_id=None):
    return {'job_id': job_id, 'status': 'blocked', 'stage': None, 'stage_index': 0, 'stage_total': len(STAGES),
        'next_action': {'type': 'resolve_dependency', 'reason': error.code, 'remedy': str(error)+' '+error.remedy},
        'artifacts': [], 'issues': [{'code': error.code, 'severity': 'FAIL', 'message': str(error)}],
        'blocking': True, 'retry': {'safe': error.code == 'JOB_BUSY', 'max': 1}}


def start(source, out_dir, language=None, presentation_type=None, source_kind='auto', requirements='', queries=None,
          slide_count=None, supplementary_paths=None, supplementary_content_included=False, supplement='off',
          explain_viz_mode='auto', page_mode=None):
    out = Path(out_dir).expanduser().resolve()
    if source_kind == 'topic':
        if not isinstance(source, str) or not source.strip():
            raise ValueError('source must contain a topic or question for source_kind=topic.')
        if queries or supplementary_paths or supplementary_content_included or supplement != 'off':
            raise ValueError('Topic jobs take a topic and requirements. Queries and supplementary inputs are for paper jobs.')
        source = source.strip()
        if language is None:
            language = 'auto'
        if presentation_type is None:
            presentation_type = 'custom'
    else:
        source = Path(source).expanduser().resolve()
        if not source.is_file():
            return error_envelope(JobError('SOURCE_NOT_FOUND', 'Source must be an existing file.', 'Provide its absolute path.'))
    if source_kind == 'auto':
        source_kind = {'.pdf': 'pdf', '.md': 'markdown', '.pptx': 'pptx'}.get(source.suffix.lower())
        if source.suffix.lower() == '.json':
            try:
                value = read(source)
                if not isinstance(value, dict):
                    raise ValueError('Expected a JSON object')
            except ValueError:
                return error_envelope(JobError('SOURCE_INVALID_JSON', 'Source JSON must be an object.', 'Repair the source JSON before starting.'))
            source_kind = 'deck_ir' if value.get('schema_version') == '2.0' else 'workflow'
    if source_kind not in SOURCE_KINDS:
        raise ValueError('Unsupported source_kind')
    if source_kind == 'pptx':
        if language is None:
            language = 'auto'
        if presentation_type is None:
            presentation_type = 'custom'
    if not isinstance(language, str) or not language.strip():
        raise ValueError('language and presentation_type are required')
    original_type = presentation_type.strip() if isinstance(presentation_type, str) else presentation_type
    presentation_type = normalize_presentation_type(presentation_type)
    validate_slide_count(slide_count)
    if supplement not in ('off', 'inline', 'pages', 'both'):
        raise ValueError('supplement must be off, inline, pages or both')
    if explain_viz_mode not in ('auto', 'off', 'prefer'):
        raise ValueError('explain_viz_mode must be auto, off or prefer')
    page_mode = resolve_page_mode(page_mode, source_kind)
    request = {'source': str(source), 'out_dir': str(out), 'language': language,
        'presentation_type': presentation_type, 'source_kind': source_kind, 'requirements': requirements,
        'supplementary_content_included': supplementary_content_included,
        'slide_count': slide_count, 'supplementary_paths': [str(Path(p).expanduser().resolve()) for p in supplementary_paths or []],
        'supplement': supplement, 'explain_viz_mode': explain_viz_mode, 'page_mode': page_mode}
    if page_mode == 'page_scene' and source_kind == 'deck_ir':
        return error_envelope(JobError('PAGE_MODE_SOURCE_MISMATCH',
            'An imported Deck IR uses page_mode=deck_ir.',
            'To author PageScene, start from a topic or a paper source.'))
    if original_type != presentation_type:
        request['presentation_context'] = original_type
    try:
        with locked(out):
            job = None
            try:
                path = out/'.totalpipe/job.json'
                if path.exists():
                    try:
                        job = read(path)
                        validate_job(job)
                        if request_identity(job['request']) != request_identity(request):
                            return error_envelope(JobError('JOB_OUTPUT_IN_USE', 'Output belongs to a different request.', 'Use a new output directory.'))
                        emit(out, 'job_resumed', job_id=job['job_id'], status='success')
                        if queries is not None and source_kind in ('pdf', 'markdown'):
                            a.check_queries(queries)
                            query_path = out/'work/queries.json'
                            if not query_path.is_file() or read(query_path) != queries:
                                invalidate(job, 'queries')
                                write(query_path, queries)
                                stage, upstream = current(job)
                                if stage['id'] == 'queries':
                                    checkpoint(job, 'queries', [query_path], upstream)
                                else:
                                    job['pending_queries'] = True
                                    save(job)
                    except a.Failure:
                        raise
                    except (ValueError, KeyError, TypeError):
                        return error_envelope(JobError('JOB_STATE_INVALID', 'Existing job cannot be reconstructed safely.'))
                else:
                    (out/'work').mkdir(parents=True, exist_ok=True)
                    job = {'schema_version': 1, 'job_id': uuid.uuid4().hex, 'created_at': datetime.now(timezone.utc).isoformat(),
                           'request': request, 'checkpoints': {}, 'inputs': {}, 'attempts': {}}
                    save(job)
                    emit(out, 'job_created', job_id=job['job_id'], status='success')
                    write(home()/'jobs'/(job['job_id']+'.json'), {'out_dir': str(out)})
                    if queries is not None and source_kind in ('pdf', 'markdown'):
                        a.check_queries(queries)
                        write(out/'work/queries.json', queries)
                        stage, upstream = current(job)
                        if stage['id'] == 'queries':
                            checkpoint(job, 'queries', [out/'work/queries.json'], upstream)
                        else:
                            job['pending_queries'] = True
                            save(job)
                    if source_kind == 'deck_ir':
                        write(out/'work/ir_prompt.json', {**a.ir_prompt({}, {}, {}, {}, supplement),
                            'imported_deck_ir': read(source), 'source_base': str(source.parent),
                            'request': {**prompt_request(request),
                                        'supplement': supplement}})
                        with span(out, job_id=job['job_id'], stage='deck_ir', operation='import'):
                            a.import_ir(source, out/'work/deck_ir.json', supplement, slide_count=slide_count)
                        stage, upstream = current(job)
                        checkpoint(job, 'deck_ir', [Path(p) for p, hashed in a.resources(out/'work/deck_ir.json').items() if hashed is not None], upstream)
                write(home()/'jobs'/(job['job_id']+'.json'), {'out_dir': str(out)})
            except a.Failure as error:
                stage, upstream = current(job)
                if not error.log:
                    feedback = out/'work/submission_feedback.json'
                    write(feedback, {'code': error.code, 'message': a.redact(str(error)),
                                     'stage': stage['id'], 'target_stage': error.target})
                    error.log = str(feedback)
                job['last_error'] = {'code': error.code, 'message': a.redact(str(error)),
                                     'action': error.action, 'target': error.target, 'log': error.log,
                                     'stage': stage['id'], 'at_stage': stage['id'], 'upstream': upstream}
                save(job)
                emit(out, 'blocked', job_id=job['job_id'], stage=stage['id'], status='failure', code=error.code)
                return envelope(job, stage, error, upstream=upstream)
    except (JobError, OSError) as error:
        return error_envelope(error if isinstance(error, JobError) else JobError('OUTPUT_UNWRITABLE', str(error)))
    return advance(job['job_id'])


def _accept(job, stage, upstream, kind, path):
    work = Path(job['request']['out_dir'])/'work'
    target = BY_ARTIFACT[kind]
    path = confined(path, work)
    if target['id'] != stage['id']:
        old = job['checkpoints'].get(target['id'], {})
        if old.get('files', {}).get(str(path)) == sha(path) or (
                old.get('patch_sha256') and old['patch_sha256'] == sha(path)):
            return  # Continue unfinished downstream components even for a duplicate submission.
        raise JobError('ARTIFACT_STAGE_MISMATCH', f'Current stage is {stage["id"]}.', 'Submit its expected artifact first.')
    attempt_key = digest([stage['id'], upstream])
    attempts = job['attempts'].setdefault(attempt_key, {'stage': stage['id'], 'upstream': upstream, 'count': 0, 'rejected': []})
    if attempts['count'] >= target['max_attempts']:
        raise a.Failure('REPLAN_LIMIT_REACHED', 'Revision budget exhausted; revise upstream inputs or request manual review.', 'review_required', stage['id'])
    if sha(path) in attempts['rejected']:
        old = job.get('last_error', {})
        raise a.Failure(old.get('code', 'ARTIFACT_UNCHANGED'),
                        'This artifact was already rejected. Revise it using the recorded feedback before resubmitting.',
                        old.get('action', 'replan'), stage['id'], old.get('log'))
    try:
        try:
            value = read(path)
        except ValueError as error:
            raise a.Failure('ARTIFACT_INVALID_JSON', 'Write valid UTF-8 JSON to expected_output.', 'author_artifact', stage['id']) from error
        patch = value if (kind in incremental.ARTIFACTS and isinstance(value, dict)
                          and 'base' in value and 'schema_version' not in value) else None
        if patch is not None:
            value = incremental.merge(job, kind, upstream, patch)
        if kind == 'queries':
            a.check_queries(value)
        elif kind == 'story_plan':
            workflow = read(work/'evidence_pointer.json')['workflow']
            a.check_story(read(work/'story_prompt.json'), value, read(workflow))
        elif kind == 'page_design':
            if job['request']['source_kind'] in ('topic', 'pptx'):
                from .topic import check_design
                try:
                    check_design(value, job['request'].get('slide_count'))
                except ValueError as error:
                    raise a.Failure('TOPIC_PAGE_DESIGN_INVALID', str(error), 'author_artifact', 'page_design') from error
            else:
                workflow = read(work/'evidence_pointer.json')['workflow']
                flow = read(workflow)
                evidence = {entry['evidence_id']: entry['text']
                            for entry in flow['evidence_registry']}
                a.check_design(value, read(work/'story_plan.json'), evidence,
                               slide_count=job['request'].get('slide_count'),
                               figures=(flow.get('artifacts') or {}).get('figure_assets_metadata') or [])
        elif kind == 'page_design_review':
            from .content_review import validate, ReviewRejected
            try:
                validate(work, value)
            except ReviewRejected as error:
                raise a.Failure('PAGE_DESIGN_REVIEW_REJECTED', str(error), 'replan', 'page_design') from error
            except (OSError, ValueError, KeyError, TypeError) as error:
                raise a.Failure('PAGE_DESIGN_REVIEW_INVALID', str(error), 'author_artifact', 'page_review') from error
        elif kind == 'scientific_review':
            from .science_review import validate, ReviewRejected
            try:
                validate(work, value)
            except ReviewRejected as error:
                raise a.Failure('SCIENTIFIC_REVIEW_REJECTED', str(error), 'replan', 'story') from error
            except (OSError, ValueError, KeyError, TypeError) as error:
                raise a.Failure('SCIENTIFIC_REVIEW_INVALID', str(error), 'author_artifact', 'scientific_review') from error
        elif kind == 'deck_ir':
            design = a.load_design(work)
            from .ir_pages import bind_sources
            value = bind_sources(value, design, work, path)
            # The design's devices are written by the compiler before validation, so an author
            # cannot forget them and the deck cannot drift away from the approved design.
            value, art_notes = a.apply_art_direction(value, design)
            if art_notes:
                write(work/'art_direction_notes.json', art_notes)
            a.check_ir(value, read(work/'normalized_content.json') if (work/'normalized_content.json').exists() else None,
                       job['request'].get('supplement', 'off'), design=design,
                       slide_count=job['request'].get('slide_count'))
        elif kind == 'visual_proposal':
            from deck_compiler.visual_planner import apply_proposal
            try:
                apply_proposal(read(work/'deck_ir.json'), value)
            except ValueError as error:
                raise a.Failure('VISUAL_PLAN_INCOMPLETE', str(error), 'replan', 'visual_design') from error
        elif kind == 'page_scene':
            from .page_scene_binding import bind as bind_scene, SceneBindingError
            try:
                value, binding = bind_scene(value, work, job['request'], source_dir=path.parent)
            except SceneBindingError as error:
                failure = a.Failure(error.code, str(error), 'author_artifact', 'page_scene')
                failure.issues = [{'code': error.code, 'severity': 'FAIL', 'message': message}
                                  for message in (error.issues or [str(error)])]
                raise failure from error
            from .page_scene_qa import validate_spec as validate_scene
            errors, _ = validate_scene(value, work/'page_scene.json')
            if errors:
                failure = a.Failure('PAGE_SCENE_INVALID', ' '.join(errors[:8]), 'author_artifact', 'page_scene')
                failure.issues = [{'code': 'PAGE_SCENE_INVALID', 'severity': 'FAIL', 'message': message}
                                  for message in errors]
                raise failure
            write(work/'page_scene_binding.json', binding)
    except a.Failure:
        hashed = sha(path)
        if hashed not in attempts['rejected']:
            attempts['rejected'].append(hashed)
            attempts['count'] += 1
        save(job)
        raise
    destination = work/(kind+'.json')
    if kind == 'deck_ir':
        # Persist the canonical representation, including the devices written from the design and
        # the authoring shorthands (latex, diagram, automatic inline math) expanded in place.
        a.persist_ir(value, path, destination)
    elif patch is not None or kind == 'page_scene' or destination != path:
        # Scene binding expands recipes and supplies bindings, provenance and
        # absolute image paths even when the author used expected_output.
        write(destination, value)
    if (kind == 'page_design' and job['request'].get('page_mode', 'deck_ir') == 'deck_ir'
            and value.get('schema_version') not in ('1.2', '1.3')):
        # The design is approved; the IR stage must now realize it instead of re-deciding it.
        a.finalize_design(work, value)
    if kind == 'page_design_review':
        a.finalize_design(work, a.load_design(work))
    if kind == 'deck_ir':
        paths = [Path(p) for p, hashed in a.resources(destination).items() if hashed is not None]
    elif kind == 'page_scene':
        from .page_scene_binding import image_paths
        paths = [destination, *image_paths(value)]
    else:
        paths = [destination]
    if kind == 'story_plan':
        if patch is not None:
            job['revision']['changed'] = sorted(patch['changes'])
        else:
            job.pop('revision', None)
    if kind in ('page_scene', 'deck_ir'):
        job.pop('revision', None)
    checkpoint(job, stage['id'], paths, upstream,
               patch_sha256=sha(path) if patch is not None and destination != path else None)
    job.pop('last_error', None)


def _repair_rejection(job, stage, failure, result):
    from .repair import SCHEMA
    out = Path(job['request']['out_dir'])
    work = out/'work'
    response = envelope(job, stage)
    limited = failure.code == 'PATCH_LIMIT_REACHED'
    dependency = failure.code in ('PATCH_PREFLIGHT_UNAVAILABLE', 'PATCH_COMMIT_FAILED', 'PATCH_INPUT_UNAVAILABLE')
    full_instructions = next((candidate for candidate in (
        work/'deck_ir_task.md', work/'ir_prompt_designed.json', work/'ir_prompt.json') if candidate.is_file()),
        COMPONENT/'schemas/deck-ir.schema.json')
    action = {'type': 'resolve_dependency' if dependency else 'replan' if limited else 'author_artifact',
        'reason': failure.code, 'artifact_kind': 'deck_ir' if limited else 'deck_ir_patch',
        'expected_output': str(work/('deck_ir.json' if limited else 'deck_ir_patch.json')),
        'schema_path': str(COMPONENT/'schemas/deck-ir.schema.json') if limited else str(SCHEMA),
        'input_path': str(work/'deck_ir.json'),
        'instructions_path': str(full_instructions if limited else SCHEMA),
        'instructions_ref': 'ir' if limited else 'deck_ir_patch', 'target_stage': 'deck_ir',
        'feedback_path': result['feedback_path'],
        'constraints': ['Preserve scientific content, provenance and font/figure floors.'], 'max_attempts': MAX_REPAIR_ATTEMPTS}
    if dependency:
        action['remedy'] = a.redact(str(failure))+' Restore dependencies/permissions, then retry the same patch.'
    if failure.code == 'PATCH_STAGE_MISMATCH':
        action = response['next_action']
    response.update(status='blocked', blocking=True, repair_result=result,
        issues=[{'code': failure.code, 'severity': 'FAIL', 'message': a.redact(str(failure)), 'path': result['feedback_path']}],
        next_action=action, retry={'safe': dependency, 'max': MAX_REPAIR_ATTEMPTS})
    return response


def _repair(job, stage, path):
    """Return a dry-run/rejection response, or accept a patch and resume downstream."""
    from . import repair
    out, work = Path(job['request']['out_dir']), Path(job['request']['out_dir'])/'work'
    path = confined(path, work)
    fingerprint = digest({'invalid_patch_sha256': sha(path)})
    base_path = work/'deck_ir.json'
    result = None
    try:
        if stage['id'] not in repair.STAGES or not base_path.is_file():
            raise a.Failure('PATCH_STAGE_MISMATCH', 'A repair requires existing canonical IR at deck_ir, '
                            'build or candidate_ready.', 'author_artifact', 'deck_ir')
        try:
            patch = read(path)
            fingerprint = repair.fingerprint(patch, path)
        except OSError as error:
            raise a.Failure('PATCH_INPUT_UNAVAILABLE', a.redact(str(error)),
                            'resolve_dependency', 'deck_ir') from error
        except (ValueError, TypeError, RecursionError) as error:
            raise a.Failure('PATCH_INVALID', 'Write finite, valid JSON using the complete patch schema.',
                            'author_artifact', 'deck_ir') from error
        repair.validate_patch(patch)
        prior = job.get('repair_receipts', {}).get(fingerprint)
        if (prior and prior.get('ir_sha256') == sha(base_path)
                and prior.get('resources_sha256') == digest(repair.resource_snapshot(base_path))):
            return None, {**prior['result'], 'status': 'already_accepted', 'candidate_unchanged': True}
        rejected = job.get('repair_rejections', {}).get(fingerprint)
        if (rejected and rejected['base_resources_sha256'] == digest(repair.resource_snapshot(base_path))
                and Path(rejected['result']['feedback_path']).is_file()):
            failure = a.Failure(rejected['code'], rejected['message'], 'author_artifact', 'deck_ir')
            result = {**rejected['result'], 'reused_preflight': True}
            emit(out, 'repair_replayed', job_id=job['job_id'], stage=stage['id'], status='failure', code=failure.code)
            return _repair_rejection(job, stage, failure, result), None
        attempts = job.get('repair_attempts', {}).get(patch['base_resources_sha256'], [])
        if len(attempts) >= MAX_REPAIR_ATTEMPTS:
            raise a.Failure('PATCH_LIMIT_REACHED', f'{MAX_REPAIR_ATTEMPTS} distinct repairs were rejected for this base. '
                            'Use full IR replan or manual review.', 'replan', 'deck_ir')
        try:
            prepared = repair.preflight(job, patch, path)
        except a.Failure:
            raise
        except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
            raise a.Failure('PATCH_PREFLIGHT_UNAVAILABLE', a.redact(str(error)),
                            'resolve_dependency', 'deck_ir') from error
        result = prepared.summary
        if patch['mode'] == 'preflight':
            job['last_repair'] = result
            save(job)
            response = envelope(job, stage)
            response['repair_result'] = result
            return response, None
        # Check once more at the commit boundary, after compiler measurement.
        if repair.resource_snapshot(base_path) != prepared.base_resources:
            raise a.Failure('PATCH_STALE', 'Base changed before patch acceptance; nothing was applied.',
                            'author_artifact', 'deck_ir')
        if any(sha(Path(path)) != expected for path, expected in prepared.measured_resources.items()):
            raise a.Failure('PATCH_STALE', 'Replacement bytes changed before acceptance; nothing was applied.',
                            'author_artifact', 'deck_ir')
        # Check upstream validity before invalidating anything. A repair never
        # rewinds Story/page_design or reconstructs model authorization.
        probe = {**job, 'checkpoints': dict(job['checkpoints'])}
        invalidate(probe, 'deck_ir')
        pending, upstream = current(probe)
        if pending['id'] != 'deck_ir':
            raise a.Failure('PATCH_STAGE_MISMATCH', 'Upstream inputs changed; advance their existing action first.',
                            'author_artifact', 'deck_ir')
        try:
            a.persist_ir(prepared.value, base_path, base_path)
        except OSError as error:
            raise a.Failure('PATCH_COMMIT_FAILED', a.redact(str(error)),
                            'author_artifact', 'deck_ir') from error
        # A failed atomic IR write must never discard the last successful checkpoints.
        invalidate(job, 'deck_ir')
        checkpoint(job, 'deck_ir', [Path(p) for p, hashed in a.resources(base_path).items() if hashed is not None], upstream)
        result = {**result, 'status': 'accepted', 'candidate_unchanged': False, 'ir_sha256': sha(base_path)}
        job.setdefault('repair_receipts', {})[fingerprint] = {
            'ir_sha256': sha(base_path), 'resources_sha256': digest(repair.resource_snapshot(base_path)), 'result': result}
        job['last_repair'] = result
        job.pop('last_error', None)
        save(job)
        emit(out, 'repair_accepted', job_id=job['job_id'], stage='deck_ir', status='success')
        return None, result
    except a.Failure as failure:
        # Rejected optional repairs leave the existing canonical/candidate and
        # its QA untouched; status can still report the last built candidate.
        measured_base = getattr(failure, 'repair_base_resources', None)
        if measured_base is not None and (
                repair.resource_snapshot(base_path) != measured_base or repair.fingerprint(patch, path) != fingerprint):
            failure = a.Failure('PATCH_STALE', 'Resources changed after measurement; retry against the current base.',
                                'author_artifact', 'deck_ir')
        if failure.code in ('PATCH_INVALID', 'PATCH_PREFLIGHT_FAILED', 'CONTENT_LOSS', 'DESIGN_REALIZATION_FAILED'):
            try:
                base_key = digest(repair.resource_snapshot(base_path))
            except (OSError, ValueError, KeyError, TypeError):
                base_key = sha(base_path) or 'missing'
            attempts = job.setdefault('repair_attempts', {}).setdefault(base_key, [])
            if fingerprint not in attempts:
                attempts.append(fingerprint)
        feedback = work/'repairs'/('rejected-'+uuid.uuid4().hex+'.json')
        write(feedback, {'code': failure.code, 'message': a.redact(str(failure)),
                         'compiler_feedback': failure.log})
        result = getattr(failure, 'repair_summary', result) or {}
        result = {**result, 'status': 'rejected', 'code': failure.code, 'candidate_unchanged': True,
                  'feedback_path': failure.log or str(feedback)}
        if (failure.code == 'PATCH_PREFLIGHT_FAILED' and result.get('counts', {}).get('FAIL', 0)
                and Path(result['feedback_path']).is_file()):
            job.setdefault('repair_rejections', {})[fingerprint] = {
                'base_resources_sha256': digest(repair.resource_snapshot(base_path)),
                'code': failure.code, 'message': a.redact(str(failure)), 'result': result}
        job['last_repair'] = result
        save(job)
        emit(out, 'repair_rejected', job_id=job['job_id'], stage=stage['id'], status='failure', code=failure.code)
        return _repair_rejection(job, stage, failure, result), None


def _native(job, stage, request):
    """Optional post-candidate action; never invalidate an OfficeCLI build to export it."""
    out = Path(job['request']['out_dir'])
    result = None
    try:
        if stage['kind'] != 'terminal':
            raise ValueError('Native acceptance requires a current built candidate; finish next_action first.')
        from .native_acceptance import execute, validate_request
        validate_request(request)
        with span(out, job_id=job['job_id'], stage='candidate_ready', operation='native_'+request['operation']):
            result = execute(job, request)
        job['last_native'] = result
    except Exception as error:
        # External PDF parsers/rasterizers have their own exception types.
        # Fail this explicit native operation without fabricating evidence;
        # cancellation (BaseException) still propagates to the host.
        result = {'operation': request.get('operation') if isinstance(request, dict) else None,
                  'status': 'failed', 'error_type': type(error).__name__, 'message': a.redact(str(error))}
        job['last_native'] = result
    finally:
        # Native QA and explicit UI records change derived evidence, not source
        # content. Refresh this checkpoint even after a post-export preview error.
        if stage['kind'] == 'terminal':
            record = job['checkpoints'].get('build')
            owned = {str(out/'build'/name) for name in ('qa_report.json', 'layout_feedback.json')}
            if record and all(path in owned or snapshot(path) == hashed
                              for path, hashed in record['files'].items()):
                checkpoint(job, 'build', record['files'], record['upstream'])
        save(job)
    response = envelope(job, stage)
    response['native_result'] = result
    if result['status'] == 'failed':
        response.update(status='blocked', blocking=True,
            next_action={'type': 'resolve_dependency', 'reason': 'NATIVE_ACCEPTANCE_FAILED',
                'remedy': result['message']+' Resolve the reported error and use current native hashes. The host must '
                          'permit macOS Apple Events/LaunchServices or Windows COM. For a locked desktop or file-access '
                          'dialog, unlock/grant access, then retry; alternatively export the exact staging '
                          'in PowerPoint, inspect every slide and submit review, then ingest its PDF.'})
    return response


def _preflight_ir(job, stage, artifact_path):
    """Inspect the submitted bytes with acceptance checks and geometry, without changing the job."""
    from deck_compiler.pipeline import compile_input
    work = Path(job['request']['out_dir'])/'work'
    path = confined(artifact_path, work)
    before, artifact_sha = a.resources(path), sha(path)
    design_draft_mode = False
    try:
        design = a.load_design(work)
    except a.Failure:
        design = None
        design_draft_mode = True
    if design is None and stage['id'] in ('page_design', 'page_review'):
        design_draft_mode = True
    from .ir_pages import bind_sources
    value, _ = a.apply_art_direction(bind_sources(read(path), design, work, path), design)
    issues = a.ir_issues(value, read(work/'normalized_content.json') if (work/'normalized_content.json').is_file() else None,
                         job['request'].get('supplement', 'off'), design,
                         None if design_draft_mode else job['request'].get('slide_count'))
    geometry = False
    try:
        with tempfile.TemporaryDirectory(prefix='totalpipe-ir-preflight-') as temporary:
            folder = Path(temporary)
            a.persist_ir(value, path, folder/'input.json')
            before.update({p: hashed for p, hashed in a.resources(folder/'input.json').items() if p != str(folder/'input.json')})
            _, _, qa = compile_input(folder/'input.json', folder, {'name': 'packer'},
                                     enable_overflow_repair=False, require_visual_design=False, explain_viz_mode='off')
            seen = {(i.get('code', i.get('rule')), i['message'], i.get('slide')) for i in issues}
            for item in qa['items']:
                # The measurement-only compiler explicitly disables enhancement;
                # this internal setting is not a finding about the submitted IR.
                if item.get('rule') == 'EXPLAIN_VIZ_DISABLED':
                    continue
                key = (item.get('rule', item.get('code')), item['message'], item.get('slide'))
                if key not in seen:
                    issues.append(item)
                    seen.add(key)
            geometry = qa['checks'].get('geometric', False)
    except (OSError, ValueError, KeyError, TypeError) as error:
        issues.append({'code': 'PREFLIGHT_DEPENDENCY_FAILED', 'severity': 'FAIL', 'message': a.redact(str(error))})
    if any(snapshot(Path(p)) != expected for p, expected in before.items()):
        issues.append({'code': 'PREFLIGHT_STALE', 'severity': 'FAIL',
                       'message': 'Input IR or its resources changed during measurement; run preflight again.'})
    counts = {level: sum(i.get('severity', 'FAIL') == level for i in issues)
              for level in ('FAIL', 'WARNING', 'REVIEW', 'INFO')}
    old = job.get('last_error')
    failure = a.Failure(old['code'], old['message'], old['action'], old.get('target'), old.get('log')) if old else None
    response = envelope(job, stage, failure)
    response['preflight_result'] = {'status': 'FAIL' if counts['FAIL'] else 'PASS',
        'artifact_sha256': artifact_sha, 'resources_sha256': digest(before), 'issues': issues, 'counts': counts, 'geometry_checked': geometry,
        'design_draft_mode': design_draft_mode,
        'job_unchanged': True, 'candidate_unchanged': True,
        'note': 'Preflight does not accept the artifact, consume revisions or replace final build/native QA.'}
    return response


def _preview_ir(job, stage, request):
    """A rendering sandbox is not an acceptance attempt or a stage transition."""
    from .ir_preview import authoring_follow_up, execute
    old = job.get('last_error')
    failure = a.Failure(old['code'], old['message'], old['action'], old.get('target'), old.get('log')) if old else None
    response = envelope(job, stage, failure)
    try:
        response['preview_result'] = execute(job, request)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        response['preview_result'] = {'status': 'FAIL', 'message': a.redact(str(error)),
                                      'job_unchanged': True, 'candidate_unchanged': True,
                                      'powerpoint_ui_review': False}
    if stage['id'] in ('page_design', 'page_review', 'deck_ir'):
        response['next_action']['preview_follow_up'] = authoring_follow_up(
            job['job_id'], request, response['preview_result'])
    return response


def _evidence_query(job, stage, request):
    """Read-only evidence retrieval across registry, source Markdown, and paired SI."""
    from .evidence_search import document_outline, read_source_lines, search_evidence

    work = Path(job['request']['out_dir'])/'work'
    pointer = work/'evidence_pointer.json'
    if not pointer.is_file():
        raise ValueError('Evidence retrieval requires a completed evidence stage.')
    workflow = read(pointer)['workflow']
    if not isinstance(request, dict):
        raise ValueError('evidence_query must be an object.')
    op = request.get('operation', 'search')
    old = job.get('last_error')
    failure = a.Failure(old['code'], old['message'], old['action'], old.get('target'), old.get('log')) if old else None
    response = envelope(job, stage, failure)
    try:
        if op == 'outline':
            result = document_outline(workflow)
        elif op == 'read_lines':
            result = read_source_lines(workflow, int(request['start']), int(request['end']), file_path=request.get('file'))
        elif op == 'search':
            result = search_evidence(
                workflow,
                request.get('query', ''),
                top_k=int(request.get('top_k', 8)),
                scope=request.get('scope', 'all'),
                modality=request.get('modality'),
                section=request.get('section'),
                extra_supplementary=job['request'].get('supplementary_paths') or [],
            )
        else:
            raise ValueError('evidence_query.operation must be search, outline, or read_lines.')
        response['evidence_result'] = {**result, 'status': 'PASS', 'job_unchanged': True}
    except (OSError, ValueError, KeyError, TypeError) as error:
        response['evidence_result'] = {'status': 'FAIL', 'message': a.redact(str(error)), 'job_unchanged': True}
    return response


def _figure_crop(job, stage, request):
    """Lossless multi-panel figure inspection and cropping without mutating job checkpoints."""
    from .figure_crop import crop_figure, inspect_figure
    from .ir_pages import _inventory

    out = Path(job['request']['out_dir'])
    work = out/'work'
    if not isinstance(request, dict) or request.get('operation') not in ('inspect', 'crop') or not isinstance(request.get('source'), str):
        raise ValueError('figure_crop requires operation ("inspect" or "crop") and source.')
    inventory = _inventory(work)
    raw_source = request['source'].strip()
    if raw_source in inventory:
        src_path = Path(inventory[raw_source]).resolve()
    else:
        allowed_roots = [out.resolve()]
        pointer = work/'evidence_pointer.json'
        if pointer.is_file():
            allowed_roots.append(Path(read(pointer)['workflow']).resolve().parent)
        candidate = Path(raw_source)
        resolved = None
        for root in allowed_roots:
            probe = candidate if candidate.is_absolute() else root/candidate
            try:
                checked = confined(probe, root)
            except ValueError:
                continue
            if checked.is_file():
                resolved = checked
                break
        if resolved is None:
            raise ValueError(f'figure_crop source not found inside job/workflow workspace: {raw_source}')
        src_path = resolved
    old = job.get('last_error')
    failure = a.Failure(old['code'], old['message'], old['action'], old.get('target'), old.get('log')) if old else None
    response = envelope(job, stage, failure)
    crops_dir = work/'crops'
    try:
        if request['operation'] == 'inspect':
            result = inspect_figure(src_path, crops_dir)
        else:
            result = crop_figure(
                src_path,
                request.get('box'),
                crops_dir,
                output_name=request.get('output_name'),
                source_figure=request.get('source_figure'),
            )
        response['figure_crop_result'] = {**result, 'status': 'PASS', 'job_unchanged': True}
    except (OSError, ValueError, KeyError, TypeError) as error:
        response['figure_crop_result'] = {'status': 'FAIL', 'message': a.redact(str(error)), 'job_unchanged': True}
    return response


def _scene_preview(job, stage, request):
    """Render selected PageScene pages natively without accepting or advancing."""
    from .page_scene_binding import bind as bind_scene
    from .page_scene_qa import preview_pages
    out = Path(job['request']['out_dir'])
    work = out/'work'
    if not isinstance(request, dict) or set(request) - {'artifact_path', 'page_ids'} or not request.get('artifact_path'):
        raise ValueError('scene_preview requires artifact_path and optional page_ids.')
    if not Path(request['artifact_path']).is_absolute():
        raise ValueError('scene_preview.artifact_path must be absolute.')
    if request.get('page_ids') is not None and (
            not isinstance(request['page_ids'], list) or not request['page_ids'] or
            any(not isinstance(page_id, str) or not page_id.strip() for page_id in request['page_ids'])):
        raise ValueError('scene_preview.page_ids must be a non-empty list of page ids.')
    path = confined(request['artifact_path'], work)
    old = job.get('last_error')
    failure = a.Failure(old['code'], old['message'], old['action'], old.get('target'), old.get('log')) if old else None
    response = envelope(job, stage, failure)
    folder = work/'previews'/'scene'/(sha(path) or 'scene')[:12]
    try:
        spec, _ = bind_scene(read(path), work, job['request'], source_dir=path.parent, allow_partial=True)
        preview_spec = folder/'scene-bound.json'
        write(preview_spec, spec)
        result = preview_pages(preview_spec, request.get('page_ids'), folder)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        result = {'status': 'FAIL', 'message': a.redact(str(error)), 'pages': [],
                  'job_unchanged': True, 'candidate_unchanged': True,
                  'powerpoint_ui_review': False}
    response['scene_preview_result'] = result
    return response


def advance(job_id, artifact_kind=None, artifact_path=None, inputs=None, replan_from=None, acknowledge=None,
            native=None, preflight=False, preview=None, scene_preview=None, evidence_query=None, figure_crop=None):
    try:
        out, _ = locate(job_id)
        with locked(out):
            _, job = locate(job_id)
            stage, upstream = current(job)
            topic = job['request']['source_kind'] in ('topic', 'pptx')
            if figure_crop is not None:
                if preflight or any(v is not None for v in (artifact_kind, artifact_path, inputs, replan_from,
                                                            acknowledge, native, preview, scene_preview, evidence_query)):
                    raise ValueError('Submit figure_crop alone; it inspects or crops figures without changing job state.')
                return _figure_crop(job, stage, figure_crop)
            if evidence_query is not None:
                if preflight or any(v is not None for v in (artifact_kind, artifact_path, inputs, replan_from,
                                                            acknowledge, native, preview, scene_preview)):
                    raise ValueError('Submit evidence_query alone; it is a read-only search without changing job state.')
                if topic:
                    raise ValueError('evidence_query is available for paper/workflow jobs after the evidence stage.')
                return _evidence_query(job, stage, evidence_query)
            if scene_preview is not None:
                if preflight or any(v is not None for v in (artifact_kind, artifact_path, inputs, replan_from,
                                                            acknowledge, native, preview)):
                    raise ValueError('Submit scene_preview alone; it renders selected pages without accepting the scene.')
                if stage['id'] != 'page_scene':
                    raise ValueError('scene_preview is available at the page_scene stage.')
                return _scene_preview(job, stage, scene_preview)
            if topic and job['request'].get('page_mode', 'page_scene') == 'page_scene' and (preview is not None or artifact_kind == 'deck_ir_patch'):
                raise ValueError('Topic jobs in page_scene mode use scene_preview for drafts or replan_from=page_scene to revise.')
            if preview is not None:
                if preflight or any(v is not None for v in (artifact_kind, artifact_path, inputs, replan_from, acknowledge, native)):
                    raise ValueError('Submit preview alone; it renders a draft without accepting or advancing it.')
                if stage['id'] not in ('page_design', 'page_review', 'deck_ir', 'design', 'visual_design', 'build', 'candidate_ready'):
                    raise ValueError('IR preview requires the page_design stage or later.')
                return _preview_ir(job, stage, preview)
            if preflight:
                if artifact_kind not in ('deck_ir', 'deck_ir_page') or not artifact_path or any(v is not None for v in (inputs, replan_from, acknowledge, native)):
                    raise ValueError('preflight=true requires only a deck_ir/deck_ir_page artifact and artifact_path.')
                if stage['id'] not in ('page_design', 'page_review', 'deck_ir'):
                    raise ValueError('IR preflight is available at the page_design, page_review, or deck_ir stage.')
                if artifact_kind == 'deck_ir_page':
                    if stage['id'] != 'deck_ir':
                        return _preflight_ir(job, stage, artifact_path)
                    from .ir_pages import submit
                    result, _ = submit(job, upstream, confined(artifact_path, out/'work'), dry=True)
                    return {**envelope(job, stage), 'page_result': result}
                return _preflight_ir(job, stage, artifact_path)
            repair_result = None
            page_result = None
            try:
                if native is not None:
                    if any(value is not None for value in (artifact_kind, artifact_path, inputs, replan_from, acknowledge)):
                        raise ValueError('Submit native as a separate operation; do not mix artifacts, inputs, replan or acknowledge.')
                    return _native(job, stage, native)
                if artifact_kind == 'deck_ir_patch':
                    if not artifact_path or inputs is not None or replan_from or acknowledge is not None:
                        raise ValueError('Submit a patch_path alone via artifact_kind=deck_ir_patch and artifact_path.')
                    response, repair_result = _repair(job, stage, artifact_path)
                    if response is not None:
                        return response
                    artifact_kind = artifact_path = None
                    stage, upstream = current(job)
                if replan_from:
                    if replan_from not in NAMES or replan_from in ('intake', 'candidate_ready'):
                        raise ValueError('Invalid replan_from')
                    if topic and replan_from not in ('page_design', 'page_scene', 'deck_ir', 'visual_design', 'build'):
                        raise ValueError('Topic jobs can replan from page_design, page_scene, deck_ir, visual_design or build.')
                    emit(out, 'replan_requested', job_id=job_id, stage=stage['id'],
                         target_stage=replan_from, status='success')
                    if NAMES.index(replan_from) <= NAMES.index('story'):
                        job.pop('revision', None)
                    if (replan_from == 'story' and stage['kind'] == 'terminal'
                            and job['request']['source_kind'] in ('pdf', 'markdown', 'workflow')):
                        incremental.begin(job)
                    invalidate(job, replan_from)
                    if NAMES.index(replan_from) <= NAMES.index('deck_ir'):
                        job.pop('ir_pages', None)
                    stage, upstream = current(job)
                if inputs is not None:
                    if (not isinstance(inputs, dict) or set(inputs) != {'model', 'reasoning_effort', 'selected_by_user'} or
                            not isinstance(inputs['model'], str) or not inputs['model'].strip() or
                            inputs['reasoning_effort'] not in ('high', 'xhigh', 'max', 'ultra') or inputs['selected_by_user'] is not True):
                        raise ValueError('Provide explicit user-selected model, high-or-stronger reasoning_effort and selected_by_user=true')
                    if topic and stage['id'] != 'page_design':
                        raise ValueError('Optional topic model input is accepted at page_design.')
                    if not topic and stage['id'] != 'model_selection' and not job['inputs']:
                        raise ValueError('Model input is only accepted at model_selection')
                    job['inputs'] = inputs
                    emit(out, 'input_accepted', job_id=job_id,
                         stage='page_design' if topic else 'model_selection', status='success')
                    stage, upstream = current(job)
                if artifact_kind == 'deck_ir_page':
                    if stage['id'] != 'deck_ir' or not artifact_path:
                        raise ValueError('Submit individual IR pages only at deck_ir.')
                    from .ir_pages import submit
                    result, assembled = submit(job, upstream, confined(artifact_path, out/'work'))
                    if not assembled:
                        return {**envelope(job, stage), 'page_result': result}
                    job.pop('revision', None)
                    checkpoint(job, 'deck_ir', [Path(p) for p, hashed in a.resources(out/'work/deck_ir.json').items() if hashed is not None], upstream)
                    job.pop('last_error', None)
                    page_result = result
                    artifact_kind = artifact_path = None
                if artifact_kind is not None or artifact_path is not None:
                    if artifact_kind not in BY_ARTIFACT or not artifact_path:
                        raise ValueError('artifact_kind and artifact_path must identify a supported artifact')
                    with span(out, job_id=job_id, stage=stage['id'], operation='accept'):
                        _accept(job, stage, upstream, artifact_kind, artifact_path)
                if acknowledge is not None:
                    if not isinstance(acknowledge, dict) or set(acknowledge) != {'reviewer', 'note', 'review_ids'}:
                        raise ValueError('acknowledge requires reviewer, note and explicit review_ids')
                    if stage['kind'] != 'terminal':
                        raise ValueError('Only a built candidate can be acknowledged')
                    from deck_compiler.qa_review import acknowledge_reviews
                    with span(out, job_id=job_id, stage='candidate_ready', operation='acknowledge'):
                        record = job['checkpoints'].get('build')
                        owned = {str((out/'build'/name).resolve()) for name in ('qa_report.json', 'layout_feedback.json')}
                        if not record or any(str(Path(path).resolve()) not in owned and snapshot(path) != hashed
                                             for path, hashed in record['files'].items()):
                            raise ValueError('Built candidate files changed since build; rebuild before acknowledging REVIEW.')
                        acknowledge_reviews(out/'build', acknowledge['reviewer'], acknowledge['note'], acknowledge['review_ids'])
                        checkpoint(job, 'build', record['files'], record['upstream'])
                save(job)
                try:
                    for _ in range(len(STAGES)):
                        stage, upstream = current(job)
                        if stage['id'] == 'queries' and job.get('pending_queries') and (out/'work/queries.json').is_file():
                            job.pop('pending_queries', None)
                            checkpoint(job, 'queries', [out/'work/queries.json'], upstream)
                            save(job)
                            continue
                        if stage['kind'] != 'component':
                            prepare_next(job, stage)
                            if job.get('revision') and stage.get('artifact') in incremental.ARTIFACTS:
                                incremental.prepare(job, stage['artifact'], upstream)
                            result = envelope(job, stage, upstream=upstream)
                            if repair_result:
                                result['repair_result'] = repair_result
                            if page_result:
                                result['page_result'] = page_result
                            emit(out, 'candidate_ready' if stage['kind'] == 'terminal' else 'waiting',
                                 job_id=job_id, stage=stage['id'],
                                 status='success' if stage['kind'] == 'terminal' else 'waiting',
                                 wait_type=result['next_action']['type'])
                            return result
                        with span(out, job_id=job_id, stage=stage['id'], operation='execute'):
                            paths = a.execute(stage['adapter'], job)
                            job.pop('last_error', None)
                            checkpoint(job, stage['id'], paths, upstream)
                except (ValueError, TypeError) as error:
                    if isinstance(error, a.Failure):
                        raise
                    raise a.Failure(getattr(error, 'code', 'COMPONENT_FAILED'), a.redact(str(error))) from error
                raise a.Failure('STAGE_LOOP', 'Stage did not reach a decision; inspect checkpoints.')
            except a.Failure as failure:
                if not failure.log:
                    feedback = out/'work/submission_feedback.json'
                    write(feedback, {'code': failure.code, 'message': a.redact(str(failure)), 'stage': stage['id'],
                                     'target_stage': failure.target,
                                     **({'details': [a.redact(message) for message in failure.details]}
                                        if getattr(failure, 'details', None) else {}),
                                     **({'issues': [{**i, 'message': a.redact(i['message'])} for i in failure.issues]}
                                        if getattr(failure, 'issues', None) else {})})
                    evidence_feedback = out/'work/evidence_feedback.json'
                    failure.log = str(evidence_feedback if failure.code == 'EVIDENCE_NOT_READY'
                                      and evidence_feedback.is_file() else feedback)
                job['last_error'] = {'code': failure.code, 'message': a.redact(str(failure)), 'action': failure.action,
                                     'target': failure.target, 'log': failure.log, 'stage': stage['id']}
                if failure.action in ('replan', 'author_artifact') and failure.target in NAMES and failure.target != stage['id']:
                    invalidate(job, failure.target)
                    target, target_upstream = current(job)
                    if target['kind'] == 'agent' and target['id'] == failure.target:
                        key = digest([target['id'], target_upstream])
                        record = job['attempts'].setdefault(key, {'stage': target['id'], 'upstream': target_upstream,
                                                                 'count': 0, 'rejected': []})
                        artifact = out/'work'/(target['artifact']+'.json')
                        hashed = sha(artifact)
                        if hashed and hashed not in record['rejected']:
                            record['count'] += 1
                            record['rejected'].append(hashed)
                    job['last_error'] = {'code': failure.code, 'message': a.redact(str(failure)), 'action': failure.action,
                                         'target': failure.target, 'log': failure.log, 'stage': stage['id']}
                pending, pending_upstream = current(job)
                job['last_error'].update({'at_stage': pending['id'], 'upstream': pending_upstream})
                save(job)
                emit(out, 'blocked', job_id=job_id, stage=stage['id'], status='failure',
                     code=failure.code, target_stage=failure.target)
                return envelope(job, pending, failure, upstream=pending_upstream)
            except (OSError, KeyError) as error:
                failure = a.Failure('COMPONENT_FAILED', a.redact(str(error)))
                pending, pending_upstream = current(job)
                job['last_error'] = {'code': failure.code, 'message': str(failure), 'action': failure.action,
                                     'target': failure.target, 'log': failure.log, 'stage': stage['id'],
                                     'at_stage': pending['id'], 'upstream': pending_upstream}
                save(job)
                emit(out, 'blocked', job_id=job_id, stage=stage['id'], status='failure', code=failure.code)
                return envelope(job, pending, failure, upstream=pending_upstream)
    except JobError as error:
        return error_envelope(error, job_id)


def status(job_id, detail='summary'):
    if detail not in ('summary', 'full'):
        raise ValueError('detail must be summary or full')
    try:
        # Read-only poll: job.json is replaced atomically via write(), so status never blocks on
        # exclusive stage execution locks during long evidence or build runs.
        _, job = locate(job_id)
        stage, upstream = current(job)
        old = job.get('last_error')
        if old and (old.get('at_stage') != stage['id'] or old.get('upstream') != upstream):
            old = None
        failure = a.Failure(old['code'], old['message'], old['action'], old.get('target'), old.get('log')) if old else None
        return envelope(job, stage, failure, detail=detail, upstream=upstream)
    except JobError as error:
        return error_envelope(error, job_id)
