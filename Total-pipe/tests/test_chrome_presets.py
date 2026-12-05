"""Unit tests for Total-pipe non-AI header/footer chrome preset library."""
import json
import tempfile
import unittest
from pathlib import Path

from pptx import Presentation

from agent.chrome_presets import (
    CHROME_BY_ID,
    CHROME_CATALOG,
    LIST_BLOCK_CATALOG,
    VALID_CHROME_IDS,
    build_open_list_block,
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

    def test_native_powerpoint_bullets_and_ordered_lists(self):
        spec = {
            'schema_version': '0.1',
            'deck_id': 'list-native-test',
            'provenance': {'mode': 'topic'},
            'theme': {'font': 'Microsoft YaHei', 'chrome': 'cn-defense-centered'},
            'pages': [{
                'id': 'P1',
                'title': '原生列表测试',
                'objects': [
                    {
                        'type': 'list',
                        'box': [0.72, 1.10, 5.50, 2.20],
                        'size': 18,
                        'bullet_style': 'square',
                        'bullet_color': '#C00000',
                        'items': [{'text': '实心大方块（Wingdings n）'}],
                    },
                    {
                        'type': 'list',
                        'box': [6.60, 1.10, 5.50, 2.20],
                        'size': 18,
                        'bullet_style': 'number',
                        'list_start': 2,
                        'items': [{'text': '自动编号条目一'}, {'text': '自动编号条目二'}],
                    },
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / 'spec.json'
            out = Path(tmp) / 'out.pptx'
            sp.write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            errors, _ = validate_spec(spec, sp)
            self.assertEqual(errors, [])
            r = Renderer(spec, sp)
            r.render_page(spec['pages'][0], 1, 1)
            r.save(out)
            prs = Presentation(out)
            xml_all = '\n'.join(s._element.xml for s in prs.slides[0].shapes)
            self.assertIn('typeface="Wingdings"', xml_all)
            self.assertIn('char="n"', xml_all)
            self.assertIn('val="C00000"', xml_all)
            self.assertIn('buAutoNum', xml_all)
            self.assertIn('type="arabicPeriod"', xml_all)
            self.assertIn('startAt="2"', xml_all)

    def test_all_seven_open_list_block_presets_render(self):
        self.assertEqual(len(LIST_BLOCK_CATALOG), 7)
        pages = []
        for idx, item in enumerate(LIST_BLOCK_CATALOG, 1):
            pid = item['id']
            objs = build_open_list_block(
                pid, [0.72, 1.20, 5.80, 4.80],
                title=item['name'],
                kicker='KEY POINTS',
                lead='核心判断：示例结论先行文案。',
                items=[{'text': '要点一：测试内容'}, {'text': '要点二：测试内容'}],
                pairs=[('维度一', '测试值一'), ('维度二', '测试值二')],
                left_col={'title': '局限', 'items': [{'text': '问题一'}]},
                right_col={'title': '改进', 'items': [{'text': '方案一'}]},
            )
            pages.append({'id': f'B{idx}', 'chrome': 'cn-defense-centered', 'title': item['name'], 'objects': objs})
        spec = {
            'schema_version': '0.1', 'deck_id': 'open-blocks-test', 'provenance': {'mode': 'topic'},
            'theme': {'font': 'Microsoft YaHei'}, 'pages': pages,
        }
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / 'blocks.json'
            out = Path(tmp) / 'blocks.pptx'
            sp.write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            r = Renderer(spec, sp)
            for i, pg in enumerate(pages, 1):
                r.render_page(pg, i, len(pages))
            r.save(out)
            self.assertEqual(len(Presentation(out).slides), 7)


if __name__ == '__main__':
    unittest.main()
