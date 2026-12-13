#!/usr/bin/env python3
"""Ingest an existing PPTX deck into lossless image assets and a structured slide manifest.

Designed for ``source_kind="pptx"`` refinement/beautification jobs so the Agent can
preserve original scientific micrographs, logos, real photos, table numbers, and chart
series while freely redesigning narrative flow and visual composition.

Usage:
    python -m agent.pptx_ingest --source path/to/draft.pptx --out-dir path/to/work
"""
import argparse
import json
from pathlib import Path
import zipfile

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE


def _extract_media(pptx_path: Path, assets_dir: Path) -> dict:
    assets_dir.mkdir(parents=True, exist_ok=True)
    inventory = {}
    with zipfile.ZipFile(pptx_path, 'r') as zf:
        for name in sorted(zf.namelist()):
            if not name.startswith('ppt/media/') or name.endswith('/'):
                continue
            fname = Path(name).name
            dest = assets_dir / fname
            dest.write_bytes(zf.read(name))
            width_px = height_px = None
            aspect = None
            try:
                with Image.open(dest) as im:
                    width_px, height_px = im.size
                    if height_px:
                        aspect = round(width_px / height_px, 3)
            except Exception:
                pass
            inventory[fname] = {
                'filename': fname,
                'path': str(dest.resolve()),
                'width_px': width_px,
                'height_px': height_px,
                'aspect_ratio': aspect,
            }
    return inventory


def _extract_chart(shape) -> dict | None:
    try:
        chart = shape.chart
        title = chart.chart_title.text_frame.text.strip() if chart.has_title else ''
        series_out = []
        categories = []
        if chart.plots:
            plot = chart.plots[0]
            try:
                categories = [str(c.label) for c in plot.categories]
            except Exception:
                categories = []
        for s in chart.series:
            vals = []
            try:
                vals = [v for v in s.values]
            except Exception:
                vals = []
            series_out.append({'name': str(s.name), 'values': vals})
        return {
            'chart_type': str(chart.chart_type),
            'title': title,
            'categories': categories,
            'series': series_out,
        }
    except Exception:
        return None


def _extract_table(shape) -> list:
    rows = []
    try:
        for row in shape.table.rows:
            rows.append([cell.text.strip() for cell in row.cells])
    except Exception:
        return []
    return rows


def _shape_image_name(slide, shape) -> str | None:
    try:
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            r_id = shape._pic.blipFill.blip.rEmbed
            rel = slide.part.rels.get(r_id)
            if rel is not None:
                return Path(rel.target_ref).name
    except Exception:
        return None
    return None


def _iter_content_shapes(shapes):
    """Keep each group together since children use group-local coordinates."""
    for shape in sorted(shapes, key=lambda s: (int(s.top or 0), int(s.left or 0))):
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _iter_content_shapes(shape.shapes)
        else:
            yield shape


def ingest_pptx(pptx_path, work_dir) -> dict:
    """Extract media, text, tables, charts, notes, and style cues from an existing PPTX."""
    pptx_path = Path(pptx_path).resolve()
    if not pptx_path.is_file():
        raise FileNotFoundError(f'Source PPTX not found: {pptx_path}')
    work_dir = Path(work_dir).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = work_dir / 'source_assets'
    inventory = _extract_media(pptx_path, assets_dir)

    prs = Presentation(str(pptx_path))
    slide_w = round(prs.slide_width / 914400.0, 3)
    slide_h = round(prs.slide_height / 914400.0, 3)

    used_in_slides = set()
    slides_out = []
    for idx, slide in enumerate(prs.slides, 1):
        texts = []
        tables = []
        charts = []
        images = []
        for shp in _iter_content_shapes(slide.shapes):
            if shp.has_table:
                tbl = _extract_table(shp)
                if tbl:
                    tables.append(tbl)
            if shp.has_chart:
                ch = _extract_chart(shp)
                if ch:
                    charts.append(ch)
            img_name = _shape_image_name(slide, shp)
            if img_name and img_name in inventory:
                used_in_slides.add(img_name)
                images.append(inventory[img_name])
            if shp.has_text_frame and not shp.has_table:
                text_val = shp.text_frame.text.strip()
                if text_val:
                    texts.append(text_val)
        notes = ''
        try:
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text.strip()
        except Exception:
            notes = ''
        title_guess = texts[0].splitlines()[0][:80] if texts else ''
        slides_out.append({
            'slide_index': idx,
            'layout': slide.slide_layout.name if slide.slide_layout else '',
            'title_guess': title_guess,
            'texts': texts,
            'tables': tables,
            'charts': charts,
            'images': images,
            'notes': notes,
        })

    master_assets = [info for name, info in inventory.items() if name not in used_in_slides]
    manifest = {
        'schema_version': '1.0',
        'source_pptx': str(pptx_path),
        'slide_count': len(slides_out),
        'slide_size_in': [slide_w, slide_h],
        'assets_dir': str(assets_dir),
        'total_assets': len(inventory),
        'master_or_layout_assets': master_assets,
        'slides': slides_out,
    }

    manifest_path = work_dir / 'source_pptx_manifest.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    outline_lines = [
        f'# Source PPTX Outline: {pptx_path.name}',
        f'- Slides: {len(slides_out)} | Canvas: {slide_w} x {slide_h} in | Extracted images: {len(inventory)}',
        f'- Assets directory: `{assets_dir}`',
        '',
    ]
    if master_assets:
        outline_lines.append('## Master / Layout Assets (Logos, Headers, Backgrounds)')
        for a in master_assets:
            outline_lines.append(f"- `{a['filename']}` ({a['width_px']}x{a['height_px']}): `{a['path']}`")
        outline_lines.append('')
    for sl in slides_out:
        outline_lines.append(f"## Slide {sl['slide_index']}: {sl['title_guess'] or '(untitled)'}")
        if sl['texts']:
            for t in sl['texts']:
                compact = ' / '.join(line.strip() for line in t.splitlines() if line.strip())
                outline_lines.append(f'- Text: {compact}')
        if sl['tables']:
            outline_lines.append(f"- Tables: {len(sl['tables'])} (first table {len(sl['tables'][0])}x{len(sl['tables'][0][0]) if sl['tables'][0] else 0})")
        if sl['charts']:
            outline_lines.append(f"- Charts: {len(sl['charts'])}")
        if sl['images']:
            imgs_str = ', '.join(f"{im['filename']}({im['width_px']}x{im['height_px']})" for im in sl['images'])
            outline_lines.append(f'- Images: {imgs_str}')
        if sl['notes']:
            outline_lines.append(f"- Notes: {sl['notes'][:160]}")
        outline_lines.append('')
    outline_path = work_dir / 'source_pptx_outline.md'
    outline_path.write_text('\n'.join(outline_lines), encoding='utf-8')

    return {
        'manifest_path': str(manifest_path),
        'outline_path': str(outline_path),
        'assets_dir': str(assets_dir),
        'slide_count': len(slides_out),
        'total_assets': len(inventory),
    }


def main():
    parser = argparse.ArgumentParser(description='Extract assets and slide manifest from an existing PPTX')
    parser.add_argument('--source', required=True)
    parser.add_argument('--out-dir', required=True)
    args = parser.parse_args()
    result = ingest_pptx(args.source, args.out_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
