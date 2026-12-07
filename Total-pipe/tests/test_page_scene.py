"""PageScene P0 guardrails: explicit boxes, density and native render input."""
import json
import tempfile
import unittest
from pathlib import Path

from pptx import Presentation

from agent.page_scene_qa import check_file, expression_report, render_spec, validate_spec


def spec(objects=None):
    return {
        'schema_version': '0.1',
        'deck_id': 'test',
        'theme': {'font': 'Microsoft YaHei'},
        'pages': [{
            'id': 'P1',
            'title': '一页测试',
            'take': '这一页只验证页面场景和渲染。',
            'objects': objects if objects is not None else [
                {'type': 'text', 'role': 'body', 'box': [0.8, 2.0, 5.0, 0.5], 'text': '测试正文', 'size': 18},
            ],
        }],
    }


class PageSceneTests(unittest.TestCase):
    def test_minimal_page_passes_and_renders_one_native_slide(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(spec(), ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            self.assertEqual(result['status'], 'PASS', result)
            out = render_spec(spec(), path, Path(temp)/'out.pptx')
            self.assertTrue(out.is_file())
            self.assertEqual(len(Presentation(str(out)).slides), 1)

    def test_bare_subscripts_render_in_native_title_body_and_table(self):
        value = spec([
            {'type': 'text', 'role': 'body', 'box': [0.8, 2.4, 5, 0.5], 'text': '改变 V_G'},
            {'type': 'table', 'box': [0.8, 3.2, 6, 1.4], 'rows': [['量', '值'], ['I_D', '1 A']]},
            {'type': 'formula', 'box': [0.8, 5, 6, 0.6], 'latex': 'V_OUT = G V_IN'},
        ])
        value['pages'][0]['title'] = '测量 V_OUT'
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'scene.json'
            pptx = render_spec(value, path, path.with_suffix('.pptx'))
            slide = Presentation(str(pptx)).slides[0]
            from agent.page_scene import M_NS
            subscripts = slide._element.findall(f'.//{{{M_NS}}}sSub/{{{M_NS}}}sub')
            self.assertEqual([''.join(node.itertext()) for node in subscripts], ['OUT', 'G', 'D', 'OUT', 'IN'])
            self.assertIsNotNone(slide._element.find(f'.//{{{M_NS}}}oMathPara'))
            self.assertEqual(expression_report(value, path)['summary']['inline_math'], 3)

    def test_overlapping_body_boxes_fail(self):
        objects = [
            {'type': 'text', 'role': 'body', 'box': [1, 2, 3, 1], 'text': 'A', 'size': 18},
            {'type': 'text', 'role': 'body', 'box': [1.5, 2.5, 3, 1], 'text': 'B', 'size': 18},
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(spec(objects), ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            self.assertEqual(result['status'], 'FAIL')
            self.assertTrue(any('text collision' in e for e in result['errors']))

    def test_too_many_body_blocks_fail(self):
        objects = [
            {'type': 'text', 'role': 'body', 'box': [0.8, 2 + i*0.8, 5, 0.5], 'text': '块%d' % i, 'size': 18}
            for i in range(5)
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(spec(objects), ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            self.assertEqual(result['status'], 'FAIL')
            self.assertTrue(any('body text blocks' in e for e in result['errors']))

    def test_body_font_floor_and_missing_image(self):
        ok_objects = [
            {'type': 'text', 'role': 'body', 'box': [0.8, 2.0, 5.0, 0.5], 'text': '十六磅正文', 'size': 16},
        ]
        objects = [
            {'type': 'text', 'role': 'body', 'box': [0.8, 2.0, 5.0, 0.5], 'text': '小字', 'size': 15.5},
            {'type': 'image', 'box': [0.8, 3.0, 2.0, 2.0], 'path': 'missing.png'},
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(spec(ok_objects), ensure_ascii=False), encoding='utf-8')
            self.assertEqual(check_file(path)['status'], 'PASS')

            path.write_text(json.dumps(spec(objects), ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            errors = '\n'.join(result['errors'])
            self.assertIn('body text below 16.0 pt', errors)
            self.assertIn('image not found', errors)

    def test_native_multilevel_list_and_group_render(self):
        objects = [
            {'type': 'list', 'role': 'body', 'box': [0.8, 2.0, 6.0, 2.0], 'size': 18, 'items': [
                {'text': '一级条目', 'level': 0, 'size': 18},
                {'text': '二级条目', 'level': 1, 'size': 18},
            ]},
            {'type': 'group', 'box': [7.2, 2.0, 4.5, 2.0], 'children': [
                {'type': 'text', 'role': 'body', 'box': [0, 0, 4.0, 0.5], 'text': '组内文本', 'size': 18},
            ]},
        ]
        with tempfile.TemporaryDirectory() as temp:
            spec_value = spec(objects)
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(spec_value, ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            self.assertEqual(result['status'], 'PASS', result)
            out = render_spec(spec_value, path, Path(temp)/'out.pptx')
            slide = Presentation(str(out)).slides[0]
            text = ' '.join(sh.text for sh in slide.shapes if hasattr(sh, 'text'))
            self.assertIn('一级条目', text)
            self.assertIn('二级条目', text)
            self.assertIn('组内文本', text)

    def test_native_formula_path_chart_and_notes_render(self):
        objects = [
            {'id': 'curve', 'type': 'path', 'box': [0.8, 3.0, 4.0, 2.0],
             'view_box': [0, 0, 100, 100],
             'commands': [['M', 0, 100], ['C', 25, 0, 75, 0, 100, 100]],
             'stroke': '#0B6E99', 'stroke_width': 2},
            {'id': 'formula', 'type': 'formula', 'box': [5.3, 2.0, 3.0, 0.8],
             'latex': r'V_{out}=G\cdot V_{in}', 'size': 22},
            {'id': 'chart', 'type': 'chart', 'box': [5.3, 3.0, 6.0, 3.0],
             'chart_type': 'line', 'categories': ['1', '2', '3'],
             'series': [{'name': 'Gain', 'values': [1, 2, 3]}],
             'x_label': 'V_in', 'y_label': 'V_out'},
        ]
        with tempfile.TemporaryDirectory() as temp:
            value = spec(objects)
            value['pages'][0]['notes'] = '讲稿留在备注里。'
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            self.assertEqual(result['status'], 'PASS', result)
            out = render_spec(value, path, Path(temp)/'out.pptx')
            prs = Presentation(str(out))
            self.assertEqual(len(prs.slides), 1)
            self.assertEqual(prs.slides[0].notes_slide.notes_text_frame.text, '讲稿留在备注里。')
            names = [shape.name for shape in prs.slides[0].shapes]
            self.assertTrue(any(name.startswith('Chart') for name in names))
            self.assertTrue(any(name.startswith('TextBox') for name in names))

    def test_title_and_take_refs_resolve_from_bindings(self):
        value = spec()
        value['bindings'] = {'P1.title': '一页测试', 'P1.take': '这一页只验证页面场景和渲染。'}
        value['pages'][0].pop('title')
        value['pages'][0].pop('take')
        value['pages'][0]['title_ref'] = 'P1.title'
        value['pages'][0]['take_ref'] = 'P1.take'
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            self.assertEqual(result['status'], 'PASS', result)
            out = render_spec(value, path, Path(temp)/'out.pptx')
            slide = Presentation(str(out)).slides[0]
            text = ' '.join(shape.text for shape in slide.shapes if hasattr(shape, 'text'))
            self.assertIn('一页测试', text)

    def test_preview_rejects_unknown_page_without_rendering(self):
        from agent.page_scene_qa import preview_pages
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(spec(), ensure_ascii=False), encoding='utf-8')
            result = preview_pages(path, ['P9'], Path(temp)/'preview')
            self.assertEqual(result['status'], 'FAIL')
            self.assertTrue(result['job_unchanged'])
            self.assertIn('unknown page ids', result['issues'][0])

    def test_copy_ref_binding_and_unresolved_ref(self):
        objects = [
            {'type': 'text', 'role': 'body', 'box': [0.8, 2.0, 5.0, 0.5], 'copy_ref': 'body', 'size': 18},
        ]
        with tempfile.TemporaryDirectory() as temp:
            spec_value = spec(objects)
            spec_value['bindings'] = {'body': '已批准正文'}
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(spec_value, ensure_ascii=False), encoding='utf-8')
            self.assertEqual(check_file(path)['status'], 'PASS')
            out = render_spec(spec_value, path, Path(temp)/'out.pptx')
            slide = Presentation(str(out)).slides[0]
            self.assertIn('已批准正文', ' '.join(sh.text for sh in slide.shapes if hasattr(sh, 'text')))

            spec_value['bindings'] = {}
            path.write_text(json.dumps(spec_value, ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            self.assertEqual(result['status'], 'FAIL')
            self.assertTrue(any('unresolved copy_ref' in e for e in result['errors']))

    def test_list_font_floor_is_16pt(self):
        ok_objects = [
            {'type': 'list', 'role': 'body', 'box': [0.8, 2.0, 6.0, 2.0], 'size': 16, 'items': [
                {'text': '十六磅列表项一', 'size': 16},
                {'text': '十六磅列表项二'},
            ]},
        ]
        bad_objects = [
            {'type': 'list', 'role': 'body', 'box': [0.8, 2.0, 6.0, 2.0], 'size': 16, 'items': [
                {'text': '过小列表项', 'size': 15.5},
            ]},
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(spec(ok_objects), ensure_ascii=False), encoding='utf-8')
            self.assertEqual(check_file(path)['status'], 'PASS')

            path.write_text(json.dumps(spec(bad_objects), ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            self.assertEqual(result['status'], 'FAIL')
            self.assertTrue(any('list item below 16.0 pt' in e for e in result['errors']), result['errors'])

    def test_long_label_over_30_chars_promoted_to_body(self):
        short_label = [
            {'type': 'text', 'role': 'label', 'box': [0.8, 2.0, 5.0, 0.5], 'text': '短标签二十字以内完全合法', 'size': 12},
        ]
        long_text = '这是一段明显超过三十个字符的长正文却被错误标记为label用来逃避正文与列表字号检查'
        long_small_label = [
            {'type': 'text', 'role': 'label', 'box': [0.8, 2.0, 8.0, 1.0], 'text': long_text, 'size': 13},
        ]
        long_body_sized_label = [
            {'type': 'text', 'role': 'label', 'box': [0.8, 2.0, 8.0, 1.0], 'text': long_text, 'size': 16},
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'scene.json'
            path.write_text(json.dumps(spec(short_label), ensure_ascii=False), encoding='utf-8')
            self.assertEqual(check_file(path)['status'], 'PASS')

            path.write_text(json.dumps(spec(long_small_label), ensure_ascii=False), encoding='utf-8')
            result = check_file(path)
            self.assertEqual(result['status'], 'FAIL')
            self.assertTrue(any('promoted to body' in e for e in result['errors']), result['errors'])

            path.write_text(json.dumps(spec(long_body_sized_label), ensure_ascii=False), encoding='utf-8')
            result_ok = check_file(path)
            self.assertEqual(result_ok['status'], 'PASS', result_ok)
            _, metrics = validate_spec(spec(long_body_sized_label), path)
            self.assertEqual(metrics[0]['body_chars'], len(long_text))

            svg_spec = spec(long_small_label)
            svg_spec['pages'][0]['svg_import'] = True
            path.write_text(json.dumps(svg_spec, ensure_ascii=False), encoding='utf-8')
            self.assertEqual(check_file(path)['status'], 'PASS')


if __name__ == '__main__':
    unittest.main()
