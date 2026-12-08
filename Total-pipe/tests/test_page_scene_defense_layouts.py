"""Second-batch defense patterns and editable PowerPoint carriers."""

from pathlib import Path
import tempfile
import unittest

from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE

from agent.chrome_presets import build_open_list_block, chrome_body_box, recommend_layout_by_logic
from agent.defense_showcase import build_defense_showcase
from agent.page_scene_qa import render_spec, validate_spec
from agent.topic import _optional_design_menu


class DefenseLayoutsTest(unittest.TestCase):
    def test_layout_menu_and_header_safe_area(self):
        menu = _optional_design_menu()
        block_ids = {block['id'] for block in menu['open_list_blocks']}
        for query, expected in [
            ('阶段 × 技术路线', 'phase-method-matrix'),
            ('跨区依赖', 'linked-feedback-panels'),
            ('证据合成', 'evidence-composition'),
            ('风险登记', 'decision-tables'),
        ]:
            self.assertIn(expected, block_ids)
            self.assertEqual(recommend_layout_by_logic(query, limit=1)[0]['block'], expected)
        page = {'chrome': 'cn-defense-title-band'}
        top = chrome_body_box({}, page)
        page['chrome_options'] = {'title_lines': 2}
        two_line = chrome_body_box({}, page)
        self.assertAlmostEqual(two_line[1] - top[1], 0.40)
        self.assertAlmostEqual(two_line[1] + two_line[3], top[1] + top[3])

    def test_feedback_validates_normalized_panel_area(self):
        with self.assertRaisesRegex(ValueError, 'inside'):
            build_open_list_block(
                'linked-feedback-panels', [0.4, 1.0, 12.5, 6.0],
                panels=[{'id': 'a', 'area': [0, 0, 0.4, 0.4]},
                        {'id': 'b', 'area': [0.9, 0, 0.4, 0.4]}],
                links=[{'from': ['a', 'right', 0.5], 'to': ['b', 'left', 0.5]}],
            )

    def test_risk_bindings_and_blank_figure(self):
        table = [{'rows': [['因素', '影响'], ['偏差', '高'], ['排期', '中']],
                  'severity': True, 'col_widths': [3, 1]}]
        objects = build_open_list_block('decision-tables', [0.4, 1.0, 12.5, 6.0], tables=table)
        native = next(obj for obj in objects if obj['type'] == 'table')
        self.assertEqual(native['cell_colors'], {'1,1': '#890101', '2,1': '#A45312'})
        self.assertAlmostEqual(sum(native['row_heights']), native['box'][3])
        panels = build_open_list_block('evidence-composition', [0.4, 1.0, 12.5, 6.0],
                                       columns=[{'title': '证据 A'}, {'title': '共同证据'}])
        placeholders = [obj for obj in panels if obj.get('dash') and obj.get('text') == '图']
        self.assertEqual(len(placeholders), 2)
        self.assertTrue(all(obj['fill'] == '#FFFFFF' for obj in placeholders))

    def test_showcase_native_carriers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            spec = build_defense_showcase(root)
            spec_path = root / 'scene.json'
            errors, metrics = validate_spec(spec, spec_path)
            self.assertEqual(errors, [])
            self.assertEqual(len(metrics), 11)
            pptx = root / 'scene.pptx'
            render_spec(spec, spec_path, pptx)
            slides = Presentation(pptx).slides
            p_xml = etree.tostring(slides[0]._element)
            self.assertIn(b'<a:custGeom', p_xml)
            self.assertIn(b'<a:buChar', p_xml)
            self.assertIn(b'<a:gradFill', p_xml)
            self.assertTrue(any(b'<a:tailEnd' in etree.tostring(shape._element)
                                for shape in slides[1].shapes if shape.shape_type == 9))
            self.assertEqual(sum(shape.has_table for shape in slides[3].shapes), 3)
            self.assertTrue(any(shape.auto_shape_type == MSO_SHAPE.TRAPEZOID
                                for shape in slides[3].shapes if shape.shape_type == 1))
            self.assertTrue(any(shape.auto_shape_type == MSO_SHAPE.ROUNDED_RECTANGLE and
                                abs(shape.adjustments[0] - 0.5) < 0.01
                                for shape in slides[5].shapes if shape.shape_type == 1))
            table = next(shape.table for shape in slides[10].shapes if shape.has_table)
            self.assertTrue(table.cell(1, 0).is_merge_origin)
            self.assertEqual(table.cell(1, 0).span_height, 3)
            self.assertTrue(table.cell(5, 0).is_spanned)
