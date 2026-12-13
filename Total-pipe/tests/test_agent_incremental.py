"""Cross-stage edits using the persisted runner and real PageScene renderer."""
from unittest.mock import patch

from agent import incremental, runner
from agent.page_scene_binding import bind
from agent.state import checkpoint, read, write
from agent_fixture import AgentCase, workflow
from test_page_scene_pipeline import page_design, page_scene


class IncrementalTests(AgentCase):
    def test_atomic_story_uses_real_contract_and_scopes_shared_paragraph(self):
        from atomic_fixture import atomic_story, atomic_design, atomic_workflow
        from pwf2rpa import Workflow, build_story_prompt
        work = self.out/'work'
        story = atomic_story()
        design = atomic_design(story)
        flow = atomic_workflow(story)
        write(work/'story_plan.json', story)
        write(work/'page_design.json', design)
        write(work/'page_scene.json', {'pages': []})
        job = {'request': {'out_dir': str(self.out), 'page_mode': 'page_scene'},
               'checkpoints': {'story': {'upstream': 'u'}}}
        incremental.begin(job)
        info = incremental.descriptor(job, 'story_plan', 'u')
        text = 'The Oracle-MNIST result is 98.58% accuracy.'
        changes = {'units.C_oracle': text, 'S3.answer': story['story'][2]['answer'].replace(
            story['content_contract']['units']['C_oracle']['text'], text)}
        merged = incremental.merge(job, 'story_plan', 'u', {'base': info['base'], 'changes': changes})
        prompt = build_story_prompt(Workflow(flow), model='test-model', reasoning_effort='high', selected_by_user=True)
        runner.a.check_story(prompt, merged, flow)
        self.assertEqual(incremental.affected(story, design, changes), ['P4'])
        self.assertEqual(incremental.affected(story, design, ['units.C_modes']), ['P1', 'P5'])
        self.assertIsNone(incremental.descriptor(job, 'story_plan', 'other'))
        write(self.out/'.totalpipe/revision.json', {})
        self.assertIsNone(incremental.descriptor(job, 'story_plan', 'u'))

    def test_condition_propagates_to_claim_reuse_and_unmapped_falls_back(self):
        story = {'content_contract': {'units': {'Q': {'applies_to': ['C']}, 'C': {}},
                                     'narrative_map': {'S1.answer': ['C']}}}
        design = {'pages': [{'id': 'p', 'content_refs': ['C']},
                            {'id': 'q', 'reuse_refs': ['C']}, {'id': 'other'}]}
        for ref in ('units.Q', 'S1.answer'):
            self.assertEqual(incremental.affected(story, design, [ref]), ['p', 'q'])
        self.assertEqual(incremental.affected(story, design, ['ending.takeaway']), ['p', 'q', 'other'])

    def test_revision_round_trip(self):
        work = self.out/'work'
        design, scene = page_design(), page_scene()
        design['pages'].append(dict(page_design()['pages'][0], id='P2'))
        design['pages'][1]['items'][0]['source'] = 'S2.answer'
        for page in design['pages']:
            page.update(role='result', shape='Single observation', anchor={'kind': 'none'},
                        rationale='Keep the result readable.')
        scene['pages'].append(dict(page_scene()['pages'][0], id='P2'))
        story = {'story': [{'answer': p['items'][0]['text'], 'evidence': ['EV0001']}
                           for p in design['pages']]}
        write(work/'story_plan.json', story)
        write(work/'page_design.json', design)
        write(work/'evidence_pointer.json', {'workflow': str(self.out/'workflow.json')})
        write(self.out/'workflow.json', workflow())
        write(work/'story_prompt.json', {})
        write(work/'normalized_content.json', {'slide_briefs': []})
        job_id = 'f'*32
        job = {'schema_version': 1, 'job_id': job_id, 'created_at': '2026-01-01T00:00:00+00:00',
               'request': {'source': str(self.source), 'out_dir': str(self.out), 'language': 'zh',
                           'presentation_type': 'group_meeting', 'source_kind': 'markdown',
                           'requirements': '', 'page_mode': 'page_scene', 'supplement': 'off'},
               'inputs': {'model': 'test-model', 'reasoning_effort': 'max', 'selected_by_user': True},
               'checkpoints': {}, 'attempts': {}}
        write(runner.home()/'jobs'/(job_id+'.json'), {'out_dir': str(self.out)})
        canonical, _ = bind(scene, work, job['request'])
        write(work/'page_scene.json', canonical)
        for name in ('queries', 'evidence', 'story_prompt', 'story', 'rpa', 'page_design', 'page_scene'):
            stage, upstream = runner.current(job)
            self.assertEqual(stage['id'], name)
            path = work/({'story': 'story_plan', 'rpa': 'normalized_content'}.get(name, name)+'.json')
            if not path.exists():
                write(path, {})
            checkpoint(job, name, [path], upstream)
        self.assertEqual(runner.advance(job_id)['status'], 'candidate_ready')
        step = runner.advance(job_id, replan_from='story')
        execute = runner.a.execute

        def component(stage, job):
            if stage == 'rpa':
                return [work/'normalized_content.json']
            return execute(stage, job)

        def submit(step, **changes):
            action = step['next_action']
            info = action['incremental']
            self.assertEqual(runner.status(job_id)['next_action']['incremental'], info)
            write(info['patch_path'], {'base': info['base'], **changes})
            return runner.advance(job_id, artifact_kind=action['artifact_kind'], artifact_path=info['patch_path'])

        text = '器件支持两种工作模式。'
        with patch.object(runner.a, 'execute', side_effect=component), patch.object(
                runner.a, 'check_story') as check_story, patch.object(
                runner.a, 'check_design', wraps=runner.a.check_design) as check_design:
            step = submit(step, changes={'S1.answer': text})
            self.assertEqual(check_story.call_args.args[1]['story'][1], story['story'][1])
            info = step['next_action']['incremental']
            self.assertEqual(info['required_page_ids'], ['P1'])
            self.assertEqual(len(read(info['context_path'])['original_pages']), 1)
            self.assertEqual(submit(step, pages=[design['pages'][1]])['issues'][0]['code'], 'REVISION_INVALID')
            design['pages'][0]['items'][0]['text'] = text
            step = submit(step, pages=design['pages'][:1])
            self.assertEqual(check_design.call_args.args[0], design)
            self.assertEqual(step['next_action']['incremental']['required_page_ids'], ['P1'])
            self.assertEqual(submit(step, pages=scene['pages'][:1], base=info['base'])['issues'][0]['code'],
                             'REVISION_STALE')
            scene['pages'][0]['objects'][0]['text'] = text
            ready = submit(step, pages=scene['pages'][:1])
        self.assertEqual(ready['status'], 'candidate_ready', ready)
        self.assertEqual(read(work/'page_scene.json')['pages'][1], canonical['pages'][1])
        report = read(self.out/'build/qa_report.json')
        stats = next(i['source'] for i in report['items'] if i['rule'] == 'PAGE_SCENE_BUILT')
        self.assertEqual(stats['reused_pages'], ['P2'])
        self.assertEqual(stats['rendered_pages'], ['P1'])
