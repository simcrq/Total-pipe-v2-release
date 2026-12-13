"""Disposable, per-slide render checkpoints for PageScene candidate builds."""
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import PIL
import pptx
from lxml import etree
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn

from .page_scene_binding import image_paths
from .state import digest, read, sha, write


def _binding_refs(value):
    if isinstance(value, list):
        for child in value:
            yield from _binding_refs(child)
    elif isinstance(value, dict):
        for name, child in value.items():
            if name.endswith('_ref') and isinstance(child, str):
                yield child
            yield from _binding_refs(child)


def _capture(slide, originals):
    images = {}
    for rel in slide.part.rels.values():
        if rel.reltype == RT.IMAGE and not rel.is_external:
            # Original micrographs can be large. Only store transformed pixels.
            blob = rel.target_part.blob
            fingerprint = sha256(blob).hexdigest()
            images[rel.rId] = ({'original': fingerprint} if fingerprint in originals
                               else {'pixels': b64encode(blob).decode('ascii')})
        elif rel.reltype not in (RT.SLIDE_LAYOUT, RT.NOTES_SLIDE):
            # Charts own additional parts (including workbooks). Render them normally.
            return None
    return {'xml': etree.tostring(slide._element, encoding='unicode'), 'images': images}


def _restore(prs, path, key, page, originals):
    try:
        record = read(path)
        data = record['data']
        if record['checksum'] != digest([key, data]):
            return False
        root = etree.fromstring(data['xml'].encode(), parser=etree.XMLParser(resolve_entities=False))
        images = {rid: (originals[item['original']].read_bytes() if 'original' in item
                        else b64decode(item['pixels'], validate=True))
                  for rid, item in data['images'].items()}
    except (OSError, ValueError, TypeError, KeyError, etree.XMLSyntaxError):
        return False

    slide = prs.slides.add_slide(prs.slide_layouts[6])
    mapping = {rid: slide.part.get_or_add_image_part(BytesIO(blob))[1]
               for rid, blob in images.items()}
    embed = qn('r:embed')
    for node in root.iter(qn('a:blip')):
        node.set(embed, mapping[node.get(embed)])
    slide._element[:] = list(root)
    slide.notes_slide.notes_text_frame.text = page.get('notes') or ''
    return True


def render_pages(renderer, folder):
    """Persist completed pages immediately, independently of candidate publication."""
    scene = renderer.spec
    pages = scene['pages']
    # A new design hash alone does not change every slide. Only topic mode
    # from provenance affects rendering.
    shared = {k: v for k, v in scene.items() if k not in ('pages', 'bindings', 'provenance')}
    base = Path(__file__).parent.parent
    sources = [sha(base / name) for name in (
        'agent/page_scene.py', 'agent/chrome_presets.py', 'agent/page_scene_cache.py',
        'totalpipe_layout/formula.py', 'totalpipe_layout/inline_math.py',
        'deck_compiler/graphic_paths.py')]
    common = digest([shared, renderer.topic, len(pages), sources, pptx.__version__, PIL.__version__])
    stats = {'reused': [], 'rendered': []}
    hashes = {}
    for index, page in enumerate(pages, 1):
        refs = set(_binding_refs(page))
        paths = {str(p) for p in image_paths({**shared, 'pages': [page]})}
        for name in paths:
            if name not in hashes:
                hashes[name] = sha(renderer.spec_path.parent / name)
        key = digest([common, index, page, {r: renderer.bindings[r] for r in refs if r in renderer.bindings},
                      {name: hashes[name] for name in paths}])
        path = folder / f'{index}.json'
        originals = {hashes[name]: renderer.spec_path.parent / name for name in paths if hashes[name]}
        if (not folder.is_symlink() and not path.is_symlink()
                and _restore(renderer.prs, path, key, page, originals)):
            stats['reused'].append(page['id'])
            continue
        renderer.render_page(page, index, len(pages))
        stats['rendered'].append(page['id'])
        data = _capture(renderer.prs.slides[-1], originals)
        if data is not None and not folder.is_symlink():
            try:
                write(path, {'checksum': digest([key, data]), 'data': data})
            except OSError:
                pass  # Cache storage is optional.
    return stats
