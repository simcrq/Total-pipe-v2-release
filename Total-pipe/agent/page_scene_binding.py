"""Bind an authored PageScene to its page design.

Paper jobs bind the approved display copy, Story and evidence anchors. Topic
jobs bind the page sequence, optional copy references and image resources.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path

from .requests import prompt_request
from .state import digest, read, write

SCHEMA = Path(__file__).with_name('schemas') / 'page-scene.schema.json'


class SceneBindingError(ValueError):
    def __init__(self, code, message, issues=None):
        super().__init__(message)
        self.code = code
        self.issues = list(issues or [])


def _page_copy(page):
    copies = page.get('display_copy')
    return [item for item in copies if isinstance(item, dict)] if isinstance(copies, list) else []


def copy_bindings(design):
    """Return copy_ref -> approved text, including page-scoped aliases.

    Bare ids are exposed only when globally unique: a design may legitimately
    reuse ``b1`` on several pages, and silently picking one would put the wrong
    sentence on a slide.
    """
    result, seen = {}, {}
    pages = design.get('pages') if isinstance(design, dict) else []
    for page in pages or []:
        page_id = page.get('id')
        # Legacy 1.0 designs keep title/take on the page instead of display_copy.
        if isinstance(page.get('title'), str) and page['title']:
            result.setdefault(f'{page_id}.title', page['title'])
        if isinstance(page.get('take'), str) and page['take']:
            result.setdefault(f'{page_id}.take', page['take'])
        for item in _page_copy(page):
            copy_id, text = item.get('id'), item.get('text')
            if not isinstance(copy_id, str) or not isinstance(text, str):
                continue
            result[f'{page_id}.{copy_id}'] = text
            if item.get('role') == 'title':
                result[f'{page_id}.title'] = text
            elif item.get('role') == 'takeaway':
                result[f'{page_id}.take'] = text
            seen.setdefault(copy_id, []).append(text)
    for copy_id, texts in seen.items():
        if len(set(texts)) == 1:
            result[copy_id] = texts[0]
    return result


def page_copy_catalog(design):
    """Machine-readable page copy for the page-scene prompt."""
    catalog = []
    for page in (design.get('pages') if isinstance(design, dict) else []) or []:
        copies = []
        evidence = []
        for item in page.get('items') or []:
            if isinstance(item, dict):
                evidence += [ref for ref in item.get('evidence') or [] if isinstance(ref, str)]
        for item in page.get('context_items') or []:
            if isinstance(item, dict):
                evidence += [ref for ref in item.get('evidence') or [] if isinstance(ref, str)]
        for item in _page_copy(page):
            copies.append({key: item.get(key) for key in ('id', 'role', 'text', 'source_refs', 'basis')
                           if item.get(key) is not None})
        catalog.append({
            'id': page.get('id'),
            'content_refs': list(page.get('content_refs') or []),
            'reuse_refs': list(page.get('reuse_refs') or []),
            'title': page.get('title'),
            'recipe': page.get('recipe'),
            'slots': page.get('slots'),
            'display_copy': copies,
            'evidence_refs': sorted(set(evidence)),
            'figures': list(page.get('figures') or []),
            'figure_sources': page.get('figure_sources') or {},
        })
    return catalog


def _approved_title(page, copies):
    for item in copies:
        if item.get('role') == 'title':
            return item.get('text')
    return page.get('title') or ''


def _approved_take(page, copies):
    for item in copies:
        if item.get('role') == 'takeaway':
            return item.get('text')
    return page.get('take') or ''


def _walk_objects(objects):
    for obj in objects or []:
        if not isinstance(obj, dict):
            continue
        yield obj
        if obj.get('type') == 'group':
            yield from _walk_objects(obj.get('children') or [])


def _object_text(obj, bindings):
    """Resolve the text the renderer paints, rejecting conflicting carriers."""
    ref = obj.get('copy_ref')
    text = obj.get('text')
    if ref:
        if ref not in bindings:
            raise SceneBindingError('PAGE_SCENE_COPY_UNRESOLVED',
                                    f'Unresolved copy_ref {ref}')
        if text is not None and text != bindings[ref]:
            raise SceneBindingError('PAGE_SCENE_COPY_DRIFT',
                                    f'{obj.get("id", ref)}: text differs from copy_ref {ref}')
        return bindings[ref]
    return text if isinstance(text, str) else ''


def _visible_texts(page, bindings, equations=None, spec=None):
    """Enumerate author-controlled text actually rendered, including nested objects."""
    yield _resolve_field(page, 'title', bindings)
    yield _resolve_field(page, 'take', bindings)
    yield page.get('section') or ''
    from .chrome_presets import resolve_chrome
    if resolve_chrome(spec or {}, page) == 'cn-lab-crimson' and _resolve_field(page, 'title', bindings):
        yield (page.get('chrome_options') or {}).get('subtitle') or ''
    for obj in _walk_objects(page.get('objects')):
        if obj.get('type') == 'list':
            for item in obj.get('items') or []:
                if isinstance(item, dict):
                    yield _object_text(item, bindings)
        elif obj.get('type') in ('text', 'shape'):
            yield _object_text(obj, bindings)
        elif obj.get('type') == 'table':
            for row in obj.get('rows') or []:
                for cell in row if isinstance(row, list) else []:
                    yield str(cell)
        elif obj.get('type') == 'formula':
            latex = obj.get('latex') or obj.get('text') or ''
            yield (equations or {}).get(latex, latex)
        elif obj.get('type') == 'chart':
            for key in ('title', 'x_label', 'y_label'):
                yield obj.get(key) or ''
            for category in obj.get('categories') or []:
                yield str(category)
            for series in obj.get('series') or []:
                yield series.get('name') or ''


def _approved_texts(page):
    copies = _page_copy(page)
    texts = {item.get('text') for item in copies if isinstance(item.get('text'), str)}
    if not copies:
        # Legacy designs have no display_copy ledger; their approved page items
        # and context items are the body-copy authority.
        texts.update(page.get(key) or '' for key in ('title', 'take'))
        for item in [*(page.get('items') or []), *(page.get('context_items') or [])]:
            if isinstance(item, dict) and isinstance(item.get('text'), str):
                texts.add(item['text'])
    if isinstance(page.get('section'), str):
        texts.add(page['section'])
    return texts


def _copy_refs(page):
    refs = []
    if page.get('title_ref'):
        refs.append(('title', page['title_ref']))
    if page.get('take_ref'):
        refs.append(('take', page['take_ref']))
    for obj in _walk_objects(page.get('objects')):
        if obj.get('copy_ref'):
            refs.append((obj.get('id', obj.get('type')), obj['copy_ref']))
        if obj.get('type') == 'list':
            for item in obj.get('items') or []:
                if isinstance(item, dict) and item.get('copy_ref'):
                    refs.append((item.get('id', 'list-item'), item['copy_ref']))
    return refs


def _numbers(text):
    return set(re.findall(r'(?<![A-Za-z])\d+(?:\.\d+)?', str(text)))


def _corpus(design, story, evidence):
    parts = []
    for page in (design.get('pages') if isinstance(design, dict) else []) or []:
        parts.append(str(page.get('id') or ''))
        parts.append(str(page.get('title') or ''))
        parts.append(str(page.get('take') or ''))
        parts.append(str(page.get('section') or ''))
        parts.append(str(page.get('figures') or []))
        parts.append(str(page.get('figure_sources') or {}))
        for item in page.get('items') or []:
            if isinstance(item, dict):
                parts.append(str(item.get('text') or ''))
        for item in page.get('context_items') or []:
            if isinstance(item, dict):
                parts.append(str(item.get('text') or ''))
        for item in _page_copy(page):
            parts.append(str(item.get('text') or ''))
    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key in ('text', 'answer', 'question', 'takeaway', 'limitation', 'title'):
                    parts.append(str(item))
                else:
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(story)
    parts.extend(str(value) for value in (evidence or {}).values())
    return '\n'.join(parts)


def _resolve_field(page, key, bindings):
    ref = page.get(key + '_ref')
    if ref:
        if ref not in bindings:
            raise SceneBindingError('PAGE_SCENE_COPY_UNRESOLVED',
                                    f'{page.get("id")}: unresolved {key}_ref {ref}')
        return bindings[ref]
    return page.get(key) or ''


def image_paths(scene):
    from .chrome_presets import chrome_asset_fields
    paths = [Path(options[field]) for options, field in chrome_asset_fields(scene)]
    for page in scene.get('pages') or []:
        for obj in _walk_objects(page.get('objects')):
            if obj.get('type') == 'image' and obj.get('path'):
                paths.append(Path(obj['path']))
    return paths


def _image_path(obj, base):
    value = obj.get('path')
    if not isinstance(value, str) or not value.strip():
        raise SceneBindingError('PAGE_SCENE_IMAGE_MISSING',
                                f'{obj.get("id", "image")}: image requires a non-empty path')
    path = Path(value)
    if not path.is_absolute():
        path = Path(base) / path
    return str(path.resolve())


def _collect_used(page, bindings, equations=None, spec=None):
    # Count rendered text, not an arbitrary copy_ref on an image or container.
    visible = {text for text in _visible_texts(page, bindings, equations, spec) if text}
    return {ref for ref, text in bindings.items() if text and text in visible}


def _expected_carriers(page):
    """Approved copy references that must be visibly realized on this page."""
    required = set()
    content_map = page.get('content_map')
    if not isinstance(content_map, dict):
        return required
    for mapping in content_map.values():
        if not isinstance(mapping, dict) or mapping.get('destination') != 'visible':
            continue
        for carrier in mapping.get('carriers') or []:
            if isinstance(carrier, dict) and carrier.get('kind') == 'copy' and carrier.get('ref'):
                required.add(carrier['ref'])
    return required


def _canonical_pages(value, design_pages, bindings, allow_partial, svg_root=None):
    if not isinstance(value, dict) or value.get('schema_version') != '0.1':
        raise SceneBindingError('PAGE_SCENE_INVALID', 'PageScene must be a 0.1 JSON object.')
    pages = value.get('pages')
    if not isinstance(pages, list) or any(not isinstance(page, dict) for page in pages):
        raise SceneBindingError('PAGE_SCENE_INVALID', 'PageScene pages must be a list of objects.')
    if any(not isinstance(page.get('id'), str) for page in pages):
        raise SceneBindingError('PAGE_SCENE_INVALID', 'Each PageScene page requires a string id.')
    if allow_partial:
        submitted = {page['id'] for page in pages}
        design_pages = [page for page in design_pages if page['id'] in submitted]
    if not pages or len(pages) != len(design_pages):
        raise SceneBindingError(
            'PAGE_SCENE_PAGE_COUNT',
            f'PageScene has {len(pages)} pages; page design has {len(design_pages)}.')
    for index, (page, planned) in enumerate(zip(pages, design_pages), 1):
        if page['id'] != planned['id']:
            raise SceneBindingError('PAGE_SCENE_PAGE_ORDER',
                                    f'Page {index} is {page["id"]!r}; page design expects {planned["id"]!r}.')

    from .page_recipes import expand_page
    canonical = copy.deepcopy(value)
    for index, page in enumerate(canonical['pages']):
        if page.get('recipe'):
            try:
                canonical['pages'][index] = expand_page(page, bindings, svg_root)
            except (KeyError, TypeError, ValueError) as error:
                raise SceneBindingError(
                    'PAGE_SCENE_RECIPE_INVALID',
                    f'{page["id"]}: recipe {page["recipe"]!r} cannot expand: {error}') from error
    return canonical, design_pages


def _bind_topic_scene(value, work, request, source_dir, allow_partial):
    from .topic import check_design
    from .chrome_presets import resolve_chrome_assets

    try:
        design = read(work/'page_design.json')
        check_design(design, request.get('slide_count'))
    except (OSError, ValueError) as error:
        raise SceneBindingError('PAGE_SCENE_DESIGN_REQUIRED', str(error)) from error

    bindings = copy_bindings(design)
    canonical, plans = _canonical_pages(value, design['pages'], bindings, allow_partial, work)
    resolve_chrome_assets(canonical, source_dir or work)
    canonical.setdefault('deck_id', design['deck_id'])
    canonical['bindings'] = bindings
    canonical['provenance'] = {'schema_version': '1.0', 'mode': 'topic', 'design_sha256': digest(design)}
    report = {**canonical['provenance'], 'pages': []}
    for page, plan in zip(canonical['pages'], plans):
        for label, ref in _copy_refs(page):
            if not isinstance(ref, str) or ref not in bindings:
                raise SceneBindingError('PAGE_SCENE_COPY_UNRESOLVED',
                                        f'{page["id"]}/{label}: unresolved copy_ref {ref!r}')
        for field in ('title', 'take', 'notes'):
            page.setdefault(field, plan.get(field, ''))
        page.setdefault('footer', False)
        for obj in _walk_objects(page.get('objects')):
            if obj.get('type') == 'image':
                obj['path'] = _image_path(obj, source_dir or work)
            if obj.get('type') == 'formula' and obj.get('copy_ref'):
                obj.setdefault('latex', bindings[obj['copy_ref']])
        report['pages'].append({'id': page['id'], 'title': _resolve_field(page, 'title', bindings)})
    return canonical, report


def bind(value, work, request=None, source_dir=None, *, allow_partial=False):
    """Validate and canonicalize a PageScene against the approved page design.

    Returns ``(canonical_scene, report)``.  Relative image paths are resolved
    against ``source_dir`` (normally the submitted artifact's directory) before
    the canonical scene is written to ``work/page_scene.json`` by the caller.
    """
    work = Path(work)
    if (request or {}).get('source_kind') in ('topic', 'pptx'):
        return _bind_topic_scene(value, work, request, source_dir, allow_partial)

    from .adapters import load_design, Failure
    from .chrome_presets import resolve_chrome_assets
    try:
        design = load_design(work)
    except Failure as error:
        raise SceneBindingError(error.code, str(error)) from error
    if not isinstance(design, dict) or not design.get('pages'):
        raise SceneBindingError('PAGE_SCENE_DESIGN_REQUIRED',
                                'PageScene requires an approved page_design.json with pages.')
    story = read(work / 'story_plan.json') if (work / 'story_plan.json').is_file() else {}
    pointer = work / 'evidence_pointer.json'
    evidence = {}
    if pointer.is_file():
        try:
            flow = read(read(pointer)['workflow'])
            evidence = {entry['evidence_id']: entry.get('text', '')
                        for entry in flow.get('evidence_registry') or []}
        except (OSError, ValueError, KeyError, TypeError):
            evidence = {}
    bindings = copy_bindings(design)
    design_pages = design['pages']
    supplement = (request or {}).get('supplement', 'off')
    if supplement == 'off':
        for page in design_pages:
            if any(item.get('basis') == 'supplement' for item in _page_copy(page)):
                raise SceneBindingError(
                    'PAGE_SCENE_SUPPLEMENT_NOT_ENABLED',
                    f'{page.get("id")}: the approved design contains supplement copy, '
                    'but this job did not enable supplement content.')
    canonical, design_pages = _canonical_pages(value, design_pages, bindings, allow_partial, work)
    resolve_chrome_assets(canonical, source_dir or work)
    known_numbers = _numbers(_corpus(design, story, evidence))
    report = {'schema_version': '1.0', 'design_sha256': digest(design),
              'copy_refs': len(bindings), 'pages': [], 'issues': []}
    canonical['bindings'] = bindings
    canonical['provenance'] = {
        'schema_version': '1.0',
        'design_sha256': digest(design),
        'story_sha256': digest(story),
        'evidence_count': len(evidence),
        'mode': 'page_design_binding',
    }
    for page, approved in zip(canonical['pages'], design_pages):
        pid = approved['id']
        copies = _page_copy(approved)
        require = _expected_carriers(approved)
        approved_title, approved_take = _approved_title(approved, copies), _approved_take(approved, copies)
        title = _resolve_field(page, 'title', bindings)
        take = _resolve_field(page, 'take', bindings)
        if approved_title and title != approved_title:
            raise SceneBindingError(
                'PAGE_SCENE_COPY_DRIFT',
                f'{pid}: title differs from approved display_copy. Use title_ref '
                f'{pid}.title (or exact approved text).')
        if approved_take and take != approved_take:
            raise SceneBindingError(
                'PAGE_SCENE_COPY_DRIFT',
                f'{pid}: take differs from approved display_copy. Use take_ref '
                f'{pid}.take (or exact approved text).')
        for label, ref in _copy_refs(page):
            if ref not in bindings:
                raise SceneBindingError('PAGE_SCENE_COPY_UNRESOLVED',
                                        f'{pid}/{label}: unresolved copy_ref {ref}')
        from deck_compiler.content_projection import standalone_math
        equations = {}
        for item in copies:
            if item.get('role') in ('body', 'label'):
                expression = standalone_math(item.get('text'))
                if expression is not None:
                    equations[expression] = item['text']
        realized = set()
        for obj in _walk_objects(page.get('objects')):
            if obj.get('type') != 'formula':
                continue
            ref = obj.get('copy_ref')
            if ref:
                expression = standalone_math(bindings[ref])
                if expression not in equations or obj.get('latex', expression) != expression or 'text' in obj:
                    raise SceneBindingError('PAGE_SCENE_COPY_DRIFT',
                                            f'{pid}: formula copy_ref must bind the exact reviewed standalone equation.')
                obj['latex'] = expression
            realized.add(obj.get('latex'))
        if equations.keys() - realized:
            raise SceneBindingError('PAGE_SCENE_COPY_MISSING',
                                    f'{pid}: realize reviewed standalone equations as native formula objects.')
        used = _collect_used(page, bindings, equations, canonical)
        # A page-scoped alias such as P1.title refers to the approved copy id
        # p1-title; count either spelling for the visibility obligation.
        aliases = {item.get('id'): f'{pid}.{item.get("id")}' for item in copies}
        for item in copies:
            if item.get('role') == 'title':
                aliases[item.get('id')] = f'{pid}.title'
            elif item.get('role') == 'takeaway':
                aliases[item.get('id')] = f'{pid}.take'
        missing = sorted(ref for ref in require
                         if ref not in used and aliases.get(ref) not in used)
        if missing:
            raise SceneBindingError(
                'PAGE_SCENE_COPY_MISSING',
                f'{pid}: approved visible copy is not realized: {", ".join(missing)}')
        evidence_refs = page.get('evidence_refs')
        approved_evidence = set()
        for item in [*(approved.get('items') or []), *(approved.get('context_items') or [])]:
            if isinstance(item, dict):
                approved_evidence.update(item.get('evidence') or [])
        if evidence_refs is None:
            evidence_refs = sorted(approved_evidence)
        elif not isinstance(evidence_refs, list) or any(not isinstance(ref, str) for ref in evidence_refs):
            raise SceneBindingError('PAGE_SCENE_EVIDENCE_INVALID',
                                    f'{pid}: evidence_refs must be a list of strings.')
        elif not set(evidence_refs) <= approved_evidence:
            raise SceneBindingError(
                'PAGE_SCENE_EVIDENCE_DRIFT',
                f'{pid}: evidence_refs not owned by this designed page: '
                f'{sorted(set(evidence_refs) - approved_evidence)}')
        else:
            evidence_refs = list(evidence_refs)
        # Only visible prose can introduce a new numeric claim.  Source labels
        # and figure identities are provenance, not scientific assertions.
        visible_texts = [text for text in _visible_texts(page, bindings, equations, canonical) if text]
        visible = '\n'.join(visible_texts)
        unknown = sorted(_numbers(visible) - known_numbers)
        if unknown:
            raise SceneBindingError(
                'PAGE_SCENE_NUMBER_UNBOUND',
                f'{pid}: visible numbers absent from approved design/Story/evidence: '
                f'{", ".join(unknown)}')
        approved_texts = _approved_texts(approved)
        unapproved = [text for text in visible_texts if text not in approved_texts]
        if unapproved:
            raise SceneBindingError(
                'PAGE_SCENE_COPY_DRIFT',
                f'{pid}: visible copy differs from this page\'s approved text: '
                f'{unapproved[0]!r}. Revise page_design and review it before changing copy.')
        for obj in _walk_objects(page.get('objects')):
            if obj.get('type') == 'image':
                obj['path'] = _image_path(obj, Path(source_dir) if source_dir else work)
        page['title'] = title
        page['take'] = take
        if approved_title:
            page['title_ref'] = f'{pid}.title'
        else:
            page.pop('title_ref', None)
        if approved_take:
            page['take_ref'] = f'{pid}.take'
        else:
            page.pop('take_ref', None)
        page['evidence_refs'] = evidence_refs
        report['pages'].append({'id': pid, 'title': title, 'take': take,
                                'required_copy': sorted(require), 'used_copy': sorted(used),
                                'evidence_refs': evidence_refs})
    return canonical, report


def _scene_example_lookup(design, request=None):
    """Attach example library catalog and per-page matches for PageScene authoring."""
    from .prompts import example_lookup
    instructions = (
        '实现页面几何前，先对照 example_lookup.per_page_suggestions 和 example_lookup.catalog，'
        '用 example_lookup.command_prefix 执行 `show <id>` 查看匹配的示例脚本，借鉴多区构图、视觉层级和空间占比。'
        '非封面页主体带 [0.72, 2.20, 11.893, 4.80] 目标可见覆盖率 45%–75%，避免保守的单列稀疏排版或大片空洞留白。'
    )
    lookup = example_lookup(instructions)
    try:
        from deck_compiler.example_index import catalog_brief, inventory, suggest_for_text
        entries = inventory()
        lookup['catalog'] = catalog_brief(entries)
        per_page = {}
        req_text = str((request or {}).get('requirements') or '')
        for page in (design.get('pages') if isinstance(design, dict) else []) or []:
            pid = page.get('id')
            if not pid:
                continue
            raw_design = page.get('design')
            design_text = raw_design if isinstance(raw_design, str) else str(raw_design or '')
            hints = [
                str(page.get('title') or ''),
                design_text,
                '原图导读' if page.get('figures') else '',
                req_text,
            ]
            per_page[pid] = suggest_for_text(' '.join(hints), entries, limit=3)
        lookup['per_page_suggestions'] = per_page
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return lookup


def prepare(work, request):
    """Write the PageScene authoring prompt and task; no scientific content."""
    from .adapters import load_design
    from .page_recipes import capabilities
    work = Path(work)
    design = load_design(work)
    if not isinstance(design, dict) or not design.get('pages'):
        raise SceneBindingError('PAGE_SCENE_DESIGN_REQUIRED',
                                'Approve page_design before preparing PageScene.')
    story = read(work / 'story_plan.json') if (work / 'story_plan.json').is_file() else {}
    pointer = work / 'evidence_pointer.json'
    evidence, figures, workflow_root = {}, [], None
    if pointer.is_file():
        try:
            workflow_path = read(pointer)['workflow']
            workflow_root = str(Path(workflow_path).parent)
            flow = read(workflow_path)
            evidence = {entry['evidence_id']: entry.get('text', '')
                        for entry in flow.get('evidence_registry') or []}
            figures = []
            for item in (flow.get('artifacts') or {}).get('figure_assets_metadata') or []:
                path = Path(item.get('path') or '')
                if not path.is_absolute():
                    path = Path(workflow_root) / path
                figures.append({'asset_id': item.get('asset_id'), 'path': str(path.resolve()),
                                'width': item.get('source_width_px'),
                                'height': item.get('source_height_px'),
                                **({'figure_context': item['figure_context']} if item.get('figure_context') else {})})
        except (OSError, ValueError, KeyError, TypeError):
            pass
    catalog = page_copy_catalog(design)
    bindings = copy_bindings(design)
    lookup = _scene_example_lookup(design, request)
    per_page = lookup.get('per_page_suggestions') or {}
    for entry in catalog:
        if entry.get('id') in per_page:
            entry['example_suggestions'] = per_page[entry['id']]
    prompt = {
        'schema_path': str(SCHEMA),
        'request': prompt_request(request or {}),
        'recipes': capabilities(),
        'example_lookup': lookup,
        'page_design': design,
        'page_catalog': catalog,
        'copy_bindings': bindings,
        'story': story,
        'evidence': evidence,
        'figures': figures,
        'workflow_root': workflow_root,
        'page_size': {'width': 13.333, 'height': 7.5, 'unit': 'inches'},
        'instructions': PAGE_SCENE_INSTRUCTIONS,
    }
    prompt_path = work / 'page_scene_prompt.json'
    write(prompt_path, prompt)
    task = work / 'page_scene_task.md'
    text = scene_task(prompt)
    task.write_text(text, encoding='utf-8')
    return [prompt_path, task]


PAGE_SCENE_INSTRUCTIONS = (
    'Author a PageScene 0.1 JSON. The approved page_design owns audience copy; the Story owns '
    'scientific meaning and evidence. Use title_ref and take_ref (and object copy_ref) from '
    'copy_bindings for approved sentences; a literal title/take/body is accepted only when it is '
    'exactly the approved text. Do not paraphrase, add claims, invent numbers, delete conditions, '
    'or move a claim to another page. All rendered text must match approved copy on this page, '
    'including recipe-generated labels/captions, table cells, formulas and chart titles/axis labels/'
    'categories/series names. A section label must match this page\'s approved section or display_copy. '
    'Revise and review page_design first if a new label or sentence is needed. '
    'Before writing page geometry, inspect page_catalog[].example_suggestions and example_lookup.catalog, '
    'and open matching reference scripts via example_lookup.command_prefix (`show <id>`) to see how '
    'multi-zone layouts (comparison lanes, directional annotations, native charts/tables/formulas, '
    'paired diagrams) balance the canvas. '
    'One clear scientific claim per page, realized with purposeful spatial coverage: target 45%-75% '
    'visible ink utilization across the body band [0.72, 2.20, 11.893, 4.80] in inches, avoiding '
    'conservative single-column sparse pages or large contiguous blank zones (>=42% empty body). '
    'Use a recipe page when one genuinely matches the page\'s visual richness: '
    '{"id":"P1","recipe":"cover","slots":{...}}; when a recipe would leave the page sparse or flatten '
    'a multi-zone design, author explicit native objects inspired by the matched library examples. '
    'A slot value may be {"copy_ref":"P1.take"} so approved copy is bound by the tool. Available '
    'recipes and slots are in prompt.recipes; recipe mode owns geometry and native affordances. '
    'Every raw object needs an explicit box in inches [x,y,w,h]; no auto-layout. The renderer '
    'draws the section chip, title and highlighted takeaway band automatically; set section as '
    '"NN · LABEL" and use title_ref/take_ref plus optional title_emphasis/take_emphasis. In the body, '
    'build two to four labelled zones rather than one full-width bullet stack: a main visual/diagram/'
    'comparison, a structured readout, and an implication or parameter summary. Use chips/shapes for '
    'subheads and large numbers for key metrics. '
    'On a figure page, name the panels, axes/conditions and feature to look at in the caption or a '
    'nearby label; do not leave the figure as an unlabelled assertion. Use clean breathing room, thin '
    'accent rules and small labels; avoid card-like filled containers and large dark fill blocks. Prefer '
    'native text/list/group/image/shape/line/table/path/formula/chart. Use path with view_box and '
    'absolute M/L/C/Q/Z commands for editable curves. For an approved standalone equation, '
    'use type=formula with copy_ref to the complete marked equation; the binder supplies exact latex for OMML. '
    'Keep explicitly marked inline equations in the approved prose. Use chart with a '
    'native editable chart data object. Group children are relative to the group origin. Put '
    'speaker notes in page.notes. Do not put production notes, review text, audit caveats or deck '
    'metadata on the slide; limitations belong on one boundary page or in notes. Check density and '
    'spatial coverage before submitting: <=14 objects, <=4 body blocks, <=260 body characters, '
    '<=3 images/tables/charts, body >=16 pt, label >=11 pt, caption >=8.5 pt, and no sparse non-cover '
    'pages flagged by PAGE_SCENE_SPARSE_LAYOUT. Preview individual pages through scene_preview '
    'and inspect the PowerPoint PNG before acceptance.'
)


def scene_task(prompt):
    pages = len(prompt.get('page_catalog') or [])
    return f"""# PageScene 任务（显式页面几何）

完整读取 `work/page_scene_prompt.json` 和 schema_path 指向的 PageScene Schema。输出
`work/page_scene.json`，共 {pages} 页，对应已批准的 page_design 页面顺序。

- **先参考案例库再排布几何**：查看每页 `page_catalog[].example_suggestions` 和 `example_lookup.catalog`，
  用 `example_lookup.command_prefix` 执行 `show <id>` 打开匹配示例（如双路线对照、四向读图、公式+参数表、
  多区综合页），借鉴其视觉分区、比例关系和空间利用，不要保守地退回单列短要点或大块空白页。
- 页面文案以 `copy_bindings` 为唯一来源。标题/结论用 `title_ref`/`take_ref`；正文、
  标签和图注用对象 `copy_ref`。只有与批准文本逐字相同才允许写字面量。
  所有文字必须属于当前页，包括 recipe 标签/图注、表格单元格、公式和图表文字；section
  使用该页批准的 section 或 display_copy。新增文案先回退设计并重审。
- `recipes` 仅在确实匹配该页视觉复杂度时使用（`{{"id":"P1","recipe":"...","slots":{{...}}}}`）；
  若 recipe 会把多区设计压平或留下大片空白，直接按匹配案例手写显式原生 `objects`。不要把 recipe 页再包一层手写坐标。
- 每页给每个对象显式 `box`（英寸）。非封面页正文带 `[0.72, 2.20, 11.893, 4.80]` 目标可见覆盖率 **45%–75%**，
  避免整页单列、角落缩成一团或出现大片连续空白（`PAGE_SCENE_SPARSE_LAYOUT` 会检测并标出最大空白区坐标）。
  不要让对象重叠，不要把说明文字塞进大面积填充卡片。
- 一页聚焦一个判断，用 2–4 个有明确分工的区承接（主视觉/原图/图示 + 结构化读图 + 结论/关键数字/条件）；
  保留原图比例、图号/面板字母和来源；论文图不能重画成示意，示意必须标 schematic。
- 页眉由渲染器统一画：section 写 `NN · LABEL`，标题/结论用 `title_ref`/`take_ref`，可用
  `title_emphasis`/`take_emphasis` 强调关键术语。用编号小标题、关键数字、图旁标注建立层级。
- 有图的页面必须有可见读图说明：点名面板、轴/条件、要看的变化和含义；不能只放图加结论。
  不把“作者主张/未验证/仅/不能”等审查口吻写进正文；局限集中到一页边界或 notes。
- 用有序呼吸感、细强调线和少量小标签分组；不要整张卡片/整条深色横幅/大面积近黑块。
  深色只用于小标签/小徽章，不用于承载大段正文。
- 原生对象：text / list（0–3 级）/ group（子对象相对组原点）/ image / shape / line（`box=[x,y,w,h]` 或 `points=[x1,y1,x2,y2]`）/
  table / path（贝塞尔）/ formula（OMML）/ chart（原生数据图）。复杂多区版型与主视觉锚点可直接调用
  `agent.chrome_presets.build_open_list_block()` 与 `agent.visual_anchors.build_visual_anchor()` 生成 `objects`。notes 写讲稿。
- 提交前运行 `pagespec-check` 检查碰撞与空间覆盖率；用 `scene_preview` 选页，
  实际打开 PowerPoint PNG 检查截断、重叠、大片留白、图注和阅读顺序。失败或稀疏页只改该页。

交付时列出页数、每页主视觉、参考的示例 ID 和真实未解决项；不要声称已完成科学审读或 PowerPoint UI 验收。"""
