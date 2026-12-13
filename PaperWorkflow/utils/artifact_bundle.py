"""Build a self-contained PaperWorkflow hand-off directory.

The Total-pipe boundary is a directory, not a loose collection of cache paths.
This module stages the OCR/source Markdown and its local image assets next to
the v4 workflow artifacts, then writes a checksummed bundle manifest.
"""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import re
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlparse

BUNDLE_VERSION = 1
IMAGE_SUFFIXES = {
    ".avif",
    ".bmp",
    ".emf",
    ".gif",
    ".heic",
    ".jpeg",
    ".jpg",
    ".pdf",
    ".png",
    ".svg",
    ".tif",
    ".tiff",
    ".webp",
    ".wmf",
}
ASSET_DIRECTORY_NAMES = {"assets", "figs", "figures", "images", "imgs", "media"}
MARKDOWN_IMAGE_TARGET_RE = re.compile(
    r"!\[[^\]]*\]\(\s*(?:<(?P<angle>[^>]+)>|(?P<plain>[^\s)]+))",
    re.IGNORECASE,
)
HTML_IMAGE_TARGET_RE = re.compile(
    r"<img\b[^>]*\bsrc\s*=\s*[\"'](?P<src>[^\"']+)[\"']",
    re.IGNORECASE,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _copy_file(source: Path, target: Path) -> None:
    """Copy one file atomically while preserving metadata when possible."""

    target.parent.mkdir(parents=True, exist_ok=True)
    if source.resolve() == target.resolve():
        return
    fd, temporary_name = tempfile.mkstemp(prefix=target.name + ".", dir=str(target.parent))
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        shutil.copy2(source, temporary)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def _asset_candidates(
    markdown_path: Path, output_dir: Path, markdown: str
) -> tuple[list[tuple[Path, Path]], dict[str, str]]:
    """Return local image assets plus publish-safe Markdown path rewrites."""

    source_root = markdown_path.parent.resolve()
    output_resolved = output_dir.resolve()
    found: dict[str, tuple[Path, Path]] = {}
    replacements: dict[str, str] = {}

    referenced_targets = [
        match.group("angle") or match.group("plain")
        for match in MARKDOWN_IMAGE_TARGET_RE.finditer(markdown)
    ]
    referenced_targets.extend(
        match.group("src") for match in HTML_IMAGE_TARGET_RE.finditer(markdown)
    )
    for raw_target in referenced_targets:
        # A single ASCII letter before ':' is a Windows drive, not a URL scheme.
        windows_drive = re.match(r"^[A-Za-z]:[\\/]", raw_target) is not None
        parsed = urlparse(raw_target)
        if windows_drive:
            raw_path = Path(raw_target)
        else:
            if parsed.scheme not in ("", "file") or parsed.netloc or raw_target.startswith(
                ("#", "data:")
            ):
                continue
            path_text = unquote(parsed.path)
            if parsed.scheme == "file" and re.match(r"^/[A-Za-z]:[\\/]", path_text):
                path_text = path_text[1:]
            raw_path = Path(path_text)
        candidate = (raw_path if raw_path.is_absolute() else source_root / raw_path).resolve()
        if not candidate.is_file() or candidate.suffix.casefold() not in IMAGE_SUFFIXES:
            continue
        try:
            relative = candidate.relative_to(source_root)
        except ValueError:
            path_hash = hashlib.sha256(str(candidate).encode()).hexdigest()[:8]
            relative = Path("assets") / "external" / f"{path_hash}-{candidate.name}"
        found[relative.as_posix()] = (candidate, relative)
        portable_target = quote(relative.as_posix(), safe="/")
        if raw_target != portable_target:
            replacements[raw_target] = portable_target

    for child in sorted(source_root.iterdir(), key=lambda item: item.name.casefold()):
        if not child.is_dir() or child.name.casefold() not in ASSET_DIRECTORY_NAMES:
            continue
        try:
            if child.resolve() == output_resolved or output_resolved.is_relative_to(
                child.resolve()
            ):
                continue
        except OSError:
            continue
        for candidate in sorted(child.rglob("*")):
            if not candidate.is_file() or candidate.suffix.casefold() not in IMAGE_SUFFIXES:
                continue
            relative = candidate.resolve().relative_to(source_root)
            found[relative.as_posix()] = (candidate.resolve(), relative)
    return list(found.values()), replacements


def image_metadata(path: Path, relative: str) -> dict[str, Any]:
    """Describe an extracted resource without assigning a scientific role or slide layout."""
    vector = path.suffix.casefold() in {'.svg', '.pdf', '.emf', '.wmf'}
    result: dict[str, Any] = {
        'asset_id': relative, 'path': relative, 'sha256': sha256_file(path),
        'image_kind': 'vector' if vector else 'raster',
        'image_format': path.suffix.lstrip('.').lower(),
        'content_type': mimetypes.guess_type(path.name)[0] or 'application/octet-stream',
        'crop_allowed': False, 'metadata_status': 'unavailable',
    }
    try:
        if path.suffix.casefold() == '.svg':
            from xml.etree import ElementTree as ET
            root = ET.parse(path).getroot()
            view = [float(v) for v in re.split(r'[\s,]+', root.get('viewBox', '').strip()) if v]
            if len(view) == 4 and view[2] > 0 and view[3] > 0:
                result.update(visual_aspect_ratio=view[2]/view[3], metadata_status='available')
        elif not vector:
            from PIL import Image
            with Image.open(path) as image:
                result.update(source_width_px=image.width, source_height_px=image.height,
                    visual_aspect_ratio=image.width/image.height,
                    image_format=(image.format or result['image_format']).lower(), metadata_status='available')
    except (ImportError, OSError, ValueError, SyntaxError):
        # Unsupported formats remain inventoried and portable; never invent pixel dimensions.
        pass
    return result


_FIGURE_LABEL = re.compile(
    r"(?i)(?<![a-z])(?P<series>extended\s+data\s+|supplementary\s+)?"
    r"(?:fig(?:ure)?\.?|图)\s*(?P<number>S?\d+)(?:[a-z])?(?![a-z0-9])"
)


def _figure_contexts(markdown: str) -> dict[str, dict[str, Any]]:
    """Index nearby caption candidates and same-number mentions in staged paper.md."""
    lines = markdown.splitlines()
    mentions = {}
    candidates = {}
    pending = []
    for line_no, line in enumerate(lines, 1):
        if not line.strip():
            continue
        targets = [m["angle"] or m["plain"] for m in MARKDOWN_IMAGE_TARGET_RE.finditer(line)]
        targets.extend(m["src"] for m in HTML_IMAGE_TARGET_RE.finditer(line))
        if targets:
            pending = [(unquote(target), line_no) for target in targets]
            continue
        for match in _FIGURE_LABEL.finditer(line):
            key = (" ".join((match["series"] or "").lower().split()), match["number"].upper())
            prefix = line[:match.start()].strip(" \t#*_")
            suffix = line[match.end():].lstrip("*_ ")
            if pending and not prefix and (not suffix or suffix[0] in ".|:：。–—-"):
                for path, image_line in pending:
                    candidates.setdefault(path, (key, image_line, line_no))
            else:
                refs = mentions.setdefault(key, [])
                if len(refs) < 4 and (not refs or refs[-1] != line_no):
                    refs.append(line_no)
        pending = []
    return {
        path: {
            "image_line": image_line,
            "caption_line": caption_line,
            "caption_excerpt": lines[caption_line - 1].strip()[:200],
            "mention_lines": mentions.get(key, []),
        }
        for path, (key, image_line, caption_line) in candidates.items()
    }


def stage_markdown_bundle(markdown_path: Path, output_dir: Path) -> dict[str, Any]:
    """Stage Markdown and extracted images into ``output_dir``.

    MinerU normally emits ``images/`` next to its Markdown.  Preserving those
    relative paths means the staged ``paper.md`` remains directly renderable.
    """

    markdown_path = markdown_path.expanduser().resolve()
    output_dir = output_dir.expanduser().resolve()
    if not markdown_path.is_file():
        raise FileNotFoundError(markdown_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    markdown = markdown_path.read_text(encoding="utf-8", errors="replace")
    assets, replacements = _asset_candidates(markdown_path, output_dir, markdown)
    for original, relative in replacements.items():
        markdown = markdown.replace(original, relative)

    target_markdown = output_dir / "paper.md"
    fd, temporary_name = tempfile.mkstemp(
        prefix=target_markdown.name + ".", dir=str(target_markdown.parent)
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        temporary.write_text(markdown, encoding="utf-8")
        os.replace(temporary, target_markdown)
    finally:
        temporary.unlink(missing_ok=True)

    copied_assets: list[str] = []
    for source, relative in assets:
        target = output_dir / relative
        _copy_file(source, target)
        copied_assets.append(relative.as_posix())

    image_roots = sorted({item.split("/", 1)[0] for item in copied_assets})
    contexts = _figure_contexts(markdown)
    metadata = [image_metadata(output_dir / path, path) for path in copied_assets]
    for asset in metadata:
        if asset["path"] in contexts:
            asset["figure_context"] = contexts[asset["path"]]
    return {
        "markdown_path": str(target_markdown),
        "original_markdown_path": str(markdown_path),
        "asset_count": len(copied_assets),
        "asset_paths": copied_assets,
        "asset_metadata": metadata,
        "asset_roots": image_roots,
        "rewritten_reference_count": len(replacements),
    }


def _role(relative_path: str) -> str:
    name = Path(relative_path).name
    if name == "workflow.json":
        return "paperworkflow_v4"
    if name == "document.manifest.json":
        return "line_addressable_manifest"
    if name == "evidence.md":
        return "evidence_report"
    if name == "paper.md":
        return "primary_markdown"
    if Path(relative_path).suffix.casefold() in IMAGE_SUFFIXES:
        return "figure_asset"
    return "supporting_artifact"


def write_bundle_manifest(
    output_dir: Path,
    *,
    workflow_id: str,
    generated_at: str | None = None,
) -> Path:
    """Write a deterministic inventory for the Total-pipe hand-off directory."""

    output_dir = output_dir.expanduser().resolve()
    manifest_path = output_dir / "bundle.manifest.json"
    files: list[dict[str, Any]] = []
    for path in sorted(output_dir.rglob("*")):
        if not path.is_file() or path == manifest_path:
            continue
        relative = path.relative_to(output_dir).as_posix()
        files.append(
            {
                "path": relative,
                "role": _role(relative),
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )

    manifest = {
        "bundle_version": BUNDLE_VERSION,
        "contract": "total-pipe.paperworkflow-v4",
        "workflow_id": workflow_id,
        "created_at": generated_at or datetime.now(UTC).isoformat(),
        "bundle_dir": ".",
        "entrypoint": "workflow.json",
        "file_count": len(files),
        "files": files,
    }
    temporary = manifest_path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(temporary, manifest_path)
    return manifest_path
