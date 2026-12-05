"""Unit tests for Total-pipe non-AI header/footer chrome preset library."""
import json
import tempfile
import unittest
from pathlib import Path

from pptx import Presentation

from agent.chrome_presets import (
    CHROME_BY_ID,
    CHROME_CATALOG,
    VALID_CHROME_IDS,
    build_showcase_spec,
    chrome_body_box,
    resolve_chrome,
    search_chrome,
)
from agent.page_scene import Renderer
from agent.page_scene_qa import validate_spec


class ChromePresetsTests(unittest.TestCase):
    def test_catalog_completeness_and_search(self):
        self.assertGreaterEqual(len(CHROME_CATALOG), 6)
        self.assertIn('cn-defense-centered', CHROME_BY_ID)
        self.assertIn('default', VALID_CHROME_IDS)
        self.assertIn('none', VALID_CHROME_IDS)
        hits = search_chrome('答辩 居中')
        self.assertTrue(hits)
        self.assertEqual(hits[0]['id'], 'cn-defense-centered')

    def test_showcase_validates_and_renders_all_presets(self):
        spec = build_showcase_spec()
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / 'showcase.json'
            pptx_path = Path(tmp) / 'showcase.pptx'
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            errors, metrics = validate_spec(spec, spec_path)
            self.assertEqual(errors, [])
            self.assertEqual(len(metrics), len(CHROME_CATALOG))
            renderer = Renderer(spec, spec_path)
            for idx, page in enumerate(spec['pages'], 1):
                renderer.render_page(page, idx, len(spec['pages']))
            renderer.save(pptx_path)
            prs = Presentation(pptx_path)
            self.assertEqual(len(prs.slides), len(CHROME_CATALOG))

    def test_invalid_chrome_rejected_by_qa(self):
        spec = build_showcase_spec()
        spec['pages'][0]['chrome'] = 'nonexistent-chrome'
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / 'bad.json'
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            errors, _ = validate_spec(spec, spec_path)
            self.assertTrue(any('chrome invalid' in err for err in errors))

    def test_resolve_and_body_box(self):
        spec = {'theme': {'chrome': 'academic-minimal'}}
        self.assertEqual(resolve_chrome(spec, {}), 'academic-minimal')
        self.assertEqual(resolve_chrome(spec, {'chrome': 'none'}), 'none')
        self.assertEqual(chrome_body_box(spec, {}), CHROME_BY_ID['academic-minimal']['body_box'])


if __name__ == '__main__':
    unittest.main()
