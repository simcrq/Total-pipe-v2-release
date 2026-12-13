"""Optional partial submissions against one accepted paper presentation."""
from pathlib import Path
from uuid import uuid4

from .state import JobError, digest, read, write


ARTIFACTS = ('story_plan', 'page_design', 'page_scene', 'deck_ir')


def begin(job):
    out = Path(job['request']['out_dir'])
    mode = job['request'].get('page_mode', 'deck_ir')
    baseline = {name: read(out/'work'/f'{name}.json') for name in ('story_plan', 'page_design', mode)}
    write(out/'.totalpipe/revision.json', baseline)
    job['revision'] = {'id': uuid4().hex, 'baseline': digest(baseline),
                       'upstream': job['checkpoints']['story']['upstream']}


def _fields(story):
    # Only expose existing text fields. Structural/evidence edits use the full protocol.
    if 'main_message' in story:
        yield 'main_message', story, 'main_message'
    for i, node in enumerate(story['story'], 1):
        yield f'S{i}.answer', node, 'answer'
        for j, _ in enumerate(node.get('key_points') or []):
            yield f'S{i}.key_points[{j}]', node['key_points'], j
    for field in ('takeaway', 'limitation'):
        if field in story.get('ending', {}):
            yield 'ending.' + field, story['ending'], field
    for ref, unit in (story.get('content_contract') or {}).get('units', {}).items():
        yield 'units.' + ref, unit, 'text'


def affected(story, design, changed):
    contract = story.get('content_contract') or {}
    units = contract.get('units', {})
    edited_units = {field[6:] for field in changed if field.startswith('units.')}
    refs = set(edited_units)
    for field in changed:
        if field.startswith('units.'):
            continue
        if field == 'main_message':
            return [p['id'] for p in design['pages']]
        mapped = set(contract.get('narrative_map', {}).get(field) or [field])
        # A narrative paragraph can summarize multiple independently owned units.
        # When an atomic edit supplies its matching prose, follow the edited units.
        if not mapped & edited_units:
            refs.update(mapped)
    # Revising a condition also affects every page reusing its parent claim.
    for ref in list(refs):
        refs.update(units.get(ref, {}).get('applies_to') or [])
    matched, ids = set(), []
    for page in design['pages']:
        used = set(page.get('content_refs', [])) | set(page.get('reuse_refs', []))
        used.update(page.get('content_map') or {})
        if page.get('takeaway_from'):
            used.add(page['takeaway_from'])
        for item in page.get('display_copy', []):
            used.update(item.get('source_refs', []))
        for item in [*page.get('items', []), *page.get('context_items', [])]:
            if isinstance(item, dict):
                source = item.get('source')
                used.update(source if isinstance(source, list) else [source])
        if used & refs:
            matched.update(used & refs)
            ids.append(page['id'])
    # Incomplete legacy mappings must not silently leave a changed fact behind.
    for ref in refs - matched:
        if not set(units.get(ref, {}).get('applies_to') or []) & matched:
            return [p['id'] for p in design['pages']]
    return ids


def _context(job, kind, upstream):
    rev = job.get('revision')
    if not rev or kind not in ARTIFACTS:
        return None
    if kind == 'story_plan':
        if upstream != rev['upstream']:
            return None
    elif not rev.get('changed') or job['checkpoints'].get('story', {}).get('upstream') != rev['upstream']:
        return None
    out = Path(job['request']['out_dir'])
    try:
        base = read(out/'.totalpipe/revision.json')
        if digest(base) != rev['baseline'] or kind not in base:
            return None
    except (OSError, ValueError):
        return None
    info = {'base': digest([rev['id'], kind, upstream]),
            'patch_path': str(out/'work'/f'{kind}.patch.json'),
            'context_path': str(out/'work'/f'{kind}.revision.json'),
            'format': 'Submit this optional patch using the same artifact_kind, or submit the full artifact.'}
    if kind == 'story_plan':
        info.update(fields=[name for name, _, _ in _fields(base[kind])],
                    changes='Map listed keys to replacement text. Keep corresponding units and narrative consistent.')
    else:
        design = base['page_design']
        ids = affected(base['story_plan'], design, rev['changed'])
        if kind in ('page_scene', 'deck_ir'):
            current = read(out/'work/page_design.json')
            order = [p['id'] for p in design['pages']]
            if order != [p['id'] for p in current['pages']]:
                return None
            if kind == 'deck_ir' and order != [p['id'] for p in base[kind]['slides']]:
                return None
            if any(current.get(k) != design.get(k) for k in set(current) | set(design) if k != 'pages'):
                return None
            ids = [p['id'] for p, q in zip(design['pages'], current['pages'])
                   if p != q or p['id'] in ids]
        info.update(changed=rev['changed'], required_page_ids=ids,
                    pages='Replace complete entries by id, including all required pages. Additional existing ids are allowed.')
        if kind == 'deck_ir':
            info['pages'] += (' Supply canonical slide objects without semantic.content_projection.'
                              ' Update speaker notes or omit them for rebinding. Keep existing assets and header.')
    return info, base[kind]


def descriptor(job, kind, upstream):
    context = _context(job, kind, upstream)
    if context:
        return context[0]


def prepare(job, kind, upstream):
    """Write a focused editing reference. Never read it back as an accepted input."""
    context = _context(job, kind, upstream)
    if not context:
        return
    info, original = context
    if kind == 'story_plan':
        focus = {'original_text': {ref: obj[key] for ref, obj, key in _fields(original)},
                 'narrative_map': (original.get('content_contract') or {}).get('narrative_map', {})}
    else:
        work = Path(job['request']['out_dir'])/'work'
        ids = set(info['required_page_ids'])
        story = read(work/'story_plan.json')
        focus = {'original_pages': [p for p in original['slides' if kind == 'deck_ir' else 'pages'] if p['id'] in ids],
                 'new_text': {ref: obj[key] for ref, obj, key in _fields(story) if ref in info['changed']}}
        if kind in ('page_scene', 'deck_ir'):
            focus['approved_pages'] = [p for p in read(work/'page_design.json')['pages'] if p['id'] in ids]
    target = Path(info['context_path'])
    content = {**info, **focus}
    try:
        if read(target) == content:
            return
    except (OSError, ValueError):
        pass
    write(target, content)


def merge(job, kind, upstream, patch):
    context = _context(job, kind, upstream)
    if not context or patch.get('base') != context[0]['base']:
        raise JobError('REVISION_STALE', 'This partial submission has no matching accepted baseline.',
                       'Refresh totalpipe_status and use its current incremental descriptor or a full artifact.')
    info, value = context
    if kind == 'story_plan':
        changes = patch.get('changes')
        fields = {ref: (obj, key) for ref, obj, key in _fields(value)}
        if (set(patch) != {'base', 'changes'} or not isinstance(changes, dict) or not changes
                or any(ref not in fields or not isinstance(text, str) or not text.strip()
                       for ref, text in changes.items())):
            raise JobError('REVISION_INVALID', 'Expected base and nonempty changes for known text fields.',
                           'Use the listed fields or submit the full Story.')
        for ref, text in changes.items():
            obj, key = fields[ref]
            obj[key] = text
    else:
        pages = patch.get('pages')
        collection = 'slides' if kind == 'deck_ir' else 'pages'
        known = {page['id'] for page in value[collection]}
        updates = {}
        if isinstance(pages, list):
            updates = {p['id']: p for p in pages if isinstance(p, dict) and isinstance(p.get('id'), str)}
        if (set(patch) != {'base', 'pages'} or not updates or len(updates) != len(pages)
                or not set(info['required_page_ids']) <= updates.keys() <= known):
            raise JobError('REVISION_INVALID', 'Expected complete replacement pages with unique existing ids.',
                           'Include all required_page_ids or submit the full artifact.')
        if kind == 'deck_ir':
            # Each new review has a new digest. bind_sources rebuilds the projection
            # from the current approved design before the full IR is validated.
            for slide in value['slides']:
                slide.get('semantic', {}).pop('content_projection', None)
        value[collection] = [updates.get(p['id'], p) for p in value[collection]]
    return value
