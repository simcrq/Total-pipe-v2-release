"""Photo-derived presets, native carriers, and measured layout regressions."""

import json
from pathlib import Path
import tempfile
import unittest

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE

from agent.chrome_presets import (
    build_open_list_block, recommend_layout_by_logic, resolve_chrome_assets,
)
from agent.page_scene_binding import image_paths
from agent.page_scene_qa import SCHEMA, check_file, render_spec, validate_spec
from agent.photo_showcase import build_photo_showcase
from agent.topic import _optional_design_menu


class PageScenePhotoLayoutsTests(unittest.TestCase):
    def test_new_logic_rules_and_menu(self):
        expected = {
            '证据矩阵': 'evidence-matrix',
            '同维对照': 'parallel-evidence-columns',
            '局部放大': 'figure-detail-callout',
            '多阶段工艺': 'staged-process-lanes',
            '里程碑时间轴': 'milestone-timeline',
            '中心辐射': 'hub-and-spoke',
        }
        menu = _optional_design_menu()
        self.assertIn('cn-academic-numbered-band', {item['id'] for item in menu['chrome_presets']})
        self.assertTrue(set(expected.values()) <= {item['id'] for item in menu['open_list_blocks']})
        for query, block in expected.items():
            self.assertEqual(recommend_layout_by_logic(query)[0]['block'], block)

    def test_matrix_shares_geometry_for_images_and_missing_panels(self):
        objects = build_open_list_block(
            'evidence-matrix', [0.7, 1.0, 11.9, 5.9],
            rows=[
                {'label': '第一组', 'figures': [{'image': {'path': 'a.png'}}, {}], 'items': ['记录峰值。']},
                {'label': '第二组', 'figures': [{}, {'path': 'b.png'}], 'items': ['记录稳定值。']},
            ], layout_options={'headers': ['条件甲', '条件乙'], 'placement': 'row'},
        )
        pictures = [obj for obj in objects if obj['type'] == 'image']
        placeholders = [obj for obj in objects if obj.get('dash')]
        self.assertEqual([obj['path'] for obj in pictures], ['a.png', 'b.png'])
        self.assertEqual(len(placeholders), 2)
        self.assertEqual(pictures[0]['box'][0], placeholders[1]['box'][0])
        self.assertEqual(pictures[0]['box'][1], placeholders[0]['box'][1])
        self.assertEqual(pictures[1]['box'][1], placeholders[1]['box'][1])
        self.assertEqual(pictures[0]['box'][2:], placeholders[1]['box'][2:])
        self.assertEqual(sum(obj['type'] == 'list' for obj in objects), 2)

    def test_measured_group_wraps_and_keeps_legacy_copy_refs(self):
        text = '沿同一工况比较各样品，并记录实际时间、响应变化与重复测试的差异。'
        options = {'tag': '条件排查', 'bullet_style': 'circle_num_outline'}
        measured = build_open_list_block(
            'dashed-badge-groups', [1, 1, 3.8, 3.5],
            groups=[{**options, 'items': [{'copy_ref': 'p.read', 'text': text, 'size': 15}]}],
        )
        legacy = build_open_list_block(
            'dashed-badge-groups', [1, 1, 3.8, 3.5],
            groups=[{**options, 'items': [{'copy_ref': 'p.read'}]}],
        )
        packed = next(obj for obj in measured if obj['type'] == 'list')
        item = packed['items'][0]
        self.assertEqual(item['text'], text)
        self.assertEqual(item['size'], 16)
        self.assertGreater(len(item['wrap_lines']), 1)
        self.assertTrue(all(len(line.strip('，。')) > 1 for line in item['wrap_lines']))
        self.assertLess(packed['box'][3], next(obj for obj in legacy if obj['type'] == 'list')['box'][3])

        spec = {'schema_version': '0.1', 'deck_id': 'wrapped-copy', 'theme': {'font': 'Microsoft YaHei'},
                'provenance': {'mode': 'topic'}, 'bindings': {'p.read': text},
                'pages': [{'id': 'p', 'chrome': 'none', 'objects': measured}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scene.json'
            self.assertEqual(validate_spec(spec, path)[0], [])
            slide = Presentation(render_spec(spec, path, path.with_suffix('.pptx'))).slides[0]
            paragraph = next(par for shape in slide.shapes if shape.has_text_frame
                             for par in shape.text_frame.paragraphs if 'circleNumDbPlain' in par._p.xml)
            self.assertEqual(paragraph.text.replace('\v', ''), text)
            self.assertEqual(paragraph._p.xml.count('<a:br'), len(item['wrap_lines']) - 1)
            item['wrap_lines'][0] += '额外结论'
            self.assertTrue(any('wrap_lines' in err for err in validate_spec(spec, path)[0]))

    def test_unreadably_dense_grid_reports_capacity(self):
        with self.assertRaisesRegex(ValueError, 'Figure slot is too small'):
            build_open_list_block('evidence-matrix', [0, 0, 5, 1],
                                  rows=[{'figures': [{}, {}]}] * 3)

    def test_focus_targets_visible_inset_not_letterbox(self):
        objects = build_open_list_block(
            'figure-detail-callout', [1, 1, 10, 5],
            main_figure={'path': 'main.png', 'aspect': 1.2},
            inset_figure={'path': 'inset.png', 'aspect': 3},
        )
        connectors = [obj['points'] for obj in objects if obj['type'] == 'line']
        inset = [obj['box'] for obj in objects if obj.get('path') == 'inset.png'][0]
        self.assertAlmostEqual(connectors[0][2], inset[0])
        self.assertGreater(connectors[0][3], inset[1])
        self.assertAlmostEqual(connectors[1][3] - connectors[0][3], inset[2] / 3)

    def test_illustrated_and_compact_bottom_timelines(self):
        nodes = [{'label': '第一周', 'figure': {'caption': '第一批'}},
                 {'label': '第二周', 'figure': {'path': 'next.png'}, 'state': 'pending'}]
        illustrated = build_open_list_block('milestone-timeline', [1, 1, 10, 5], milestones=nodes)
        self.assertTrue(any(obj.get('path') == 'next.png' for obj in illustrated))
        compact = build_open_list_block(
            'milestone-timeline', [1, 1, 10, 5], milestones=[{'label': '准备'}, {'label': '复测'}],
            main_figure={}, layout_options={'axis': 'bottom'}, items=['复测曲线归档。'])
        axis_y = next(obj['box'][1] for obj in compact if obj['type'] == 'line')
        frame = next(obj['box'] for obj in compact if obj.get('dash') and obj['type'] == 'shape')
        self.assertLess(frame[1] + frame[3], axis_y)

    def test_chrome_logo_paths_follow_bound_and_preview_scene(self):
        spec = {'theme': {'chrome': 'cn-lab-crimson', 'chrome_options': {'logo_right': 'deck.png'}},
                'pages': [{'chrome_options': {'logo_footer': 'mark.png'}},
                          {'chrome': 'none', 'chrome_options': {'logo_right': 'unused.png'}}]}
        with tempfile.TemporaryDirectory() as tmp:
            resolve_chrome_assets(spec, Path(tmp))
            self.assertEqual({path.name for path in image_paths(spec)}, {'deck.png', 'mark.png'})
            self.assertTrue(all(path.parent == Path(tmp).resolve() for path in image_paths(spec)))

    def test_showcase_schema_qa_and_native_objects(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            spec = build_photo_showcase(folder)
            schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
            theme_chrome = schema['properties']['theme']['properties']['chrome']['enum']
            page_chrome = schema['properties']['pages']['items']['properties']['chrome']['enum']
            self.assertEqual(theme_chrome, page_chrome)
            self.assertIn('cn-academic-numbered-band', page_chrome)
            path = folder / 'showcase.json'
            path.write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            report = check_file(path)
            self.assertEqual(report['status'], 'PASS', report['errors'])
            self.assertFalse(any(page['sparse'] for page in report['metrics']))
            density = {page['page_id']: page for page in report['metrics']}
            self.assertGreaterEqual(density['matrix-side']['body_chars'], 140)
            self.assertEqual(density['matrix-bottom']['visuals'], 8)
            self.assertGreaterEqual(density['parallel-columns']['body_chars'], 140)
            self.assertGreaterEqual(density['framed-evidence']['body_chars'], 160)
            self.assertEqual(density['process-lanes']['visuals'], 16)
            self.assertGreaterEqual(density['process-lanes']['body_chars'], 28)
            slides = Presentation(render_spec(spec, path, path.with_suffix('.pptx'))).slides
            self.assertEqual(len(slides), 9)
            self.assertIn('gradFill', slides[0]._element.xml)
            self.assertIn('buChar', slides[0]._element.xml)
            self.assertIn('8A4C35', slides[2]._element.xml)
            self.assertIn('tailEnd', slides[4]._element.xml)
            self.assertIn('8A4A2F', slides[5]._element.xml)
            self.assertIn('circleNumDbPlain', slides[7]._element.xml)
            self.assertIn('arabicPeriod', slides[7]._element.xml)
            def red_shapes(slide):
                return [shape for shape in slide.shapes
                        if shape._element.xpath('./p:spPr/a:solidFill/a:srgbClr/@val') == ['890101']]

            matrix_badges = red_shapes(slides[0])
            self.assertEqual(len(matrix_badges), 3)
            for badge in [*matrix_badges, *red_shapes(slides[7]), *red_shapes(slides[8])]:
                self.assertEqual(badge.auto_shape_type, MSO_SHAPE.ROUNDED_RECTANGLE)
                self.assertAlmostEqual(badge.adjustments[0], 0.16)
            comparison = red_shapes(slides[2])
            self.assertEqual([shape.auto_shape_type for shape in comparison],
                             [MSO_SHAPE.ROUNDED_RECTANGLE, MSO_SHAPE.RECTANGLE])


if __name__ == '__main__':
    unittest.main()
