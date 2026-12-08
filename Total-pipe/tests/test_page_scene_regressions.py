"""Regression coverage for approved copy, canonical saves and image checkpoints."""
import copy
from unittest.mock import patch

from PIL import Image

from agent import runner
from agent.page_scene_binding import SceneBindingError, bind
from agent.page_scene_build import build
from agent.page_scene_qa import validate_spec
from agent.state import read, sha, valid_record, write
from agent_fixture import AgentCase
from test_page_scene_pipeline import page_design, page_scene


class PageSceneRegressionTests(AgentCase):
    def prepare(self):
        work = self.out/'work'
        write(work/'page_design.json', page_design())
        return work

    def job(self):
        return {'job_id': 'c'*32,
                'request': {'out_dir': str(self.out), 'source': str(self.source),
                            'source_kind': 'markdown', 'page_mode': 'page_scene'},
                'checkpoints': {}, 'inputs': {}, 'attempts': {}}

    def atomic_design(self):
        design = page_design()
        design['schema_version'] = '1.3'
        page = design['pages'][0]
        page['display_copy'] = [
            {'id': 'title', 'role': 'title', 'text': page['title']},
            {'id': 'take', 'role': 'takeaway', 'text': page['take']},
            {'id': 'body', 'role': 'body', 'text': page['items'][0]['text']},
        ]
        return design

    def test_unapproved_body_is_rejected_even_without_new_numbers(self):
        work = self.prepare()
        value = page_scene()
        value['pages'][0]['objects'][0]['text'] = '所有偏置条件下功能都得到保证。'
        with self.assertRaises(SceneBindingError) as caught:
            bind(value, work)
        self.assertEqual(caught.exception.code, 'PAGE_SCENE_COPY_DRIFT')

    def test_unapproved_copy_is_rejected_in_all_rendered_carriers(self):
        work = self.prepare()
        claim = '所有偏置条件下功能都得到保证。'
        objects = [
            {'type': 'text', 'text': claim},
            {'type': 'shape', 'text': claim},
            {'type': 'list', 'items': [{'text': claim}]},
            {'type': 'table', 'rows': [[claim]]},
            {'type': 'formula', 'latex': 'x=y'},
            *[{'type': 'chart', key: claim} for key in ('title', 'x_label', 'y_label')],
            {'type': 'chart', 'categories': [claim]},
            {'type': 'chart', 'series': [{'name': claim, 'values': [1]}]},
            {'type': 'group', 'children': [{'type': 'text', 'text': claim}]},
        ]
        for obj in objects:
            with self.subTest(obj=obj), patch('agent.adapters.load_design',
                                             return_value=self.atomic_design()):
                value = page_scene()
                value['pages'][0]['objects'].append(obj)
                with self.assertRaises(SceneBindingError) as caught:
                    bind(value, work)
                self.assertEqual(caught.exception.code, 'PAGE_SCENE_COPY_DRIFT')

    def test_approved_literals_and_references_bind_to_actual_rendered_copy(self):
        work = self.prepare()
        design = self.atomic_design()
        page = design['pages'][0]
        page['display_copy'].extend([
            {'id': 'label', 'role': 'label', 'text': '器件'},
            {'id': 'formula', 'role': 'label', 'text': 'x=y'},
        ])
        page['content_map'] = {'C1': {'destination': 'visible',
                                     'carriers': [{'kind': 'copy', 'ref': 'body'}]}}
        value = page_scene()
        objects = value['pages'][0]['objects']
        objects[0] = {**objects[0], 'copy_ref': 'P1.body'}
        objects.extend([
            {'type': 'shape', 'copy_ref': 'P1.label'},
            {'type': 'list', 'items': [{'copy_ref': 'P1.label'}]},
            {'type': 'table', 'rows': [['器件']]},
            {'type': 'formula', 'latex': 'x=y'},
            {'type': 'chart', 'title': '器件', 'x_label': '器件', 'y_label': '器件',
             'categories': ['器件'], 'series': [{'name': '器件'}]},
        ])
        with patch('agent.adapters.load_design', return_value=design):
            _, report = bind(value, work)
            self.assertIn('P1.body', report['pages'][0]['used_copy'])
            # A ref on an image must not stand in for visible body copy.
            hidden = copy.deepcopy(value)
            hidden['pages'][0]['objects'][0] = {'type': 'image', 'copy_ref': 'P1.body',
                                              'path': 'figure.png'}
            with self.assertRaises(SceneBindingError) as caught:
                bind(hidden, work)
            self.assertEqual(caught.exception.code, 'PAGE_SCENE_COPY_MISSING')
            conflicting = copy.deepcopy(value)
            conflicting['pages'][0]['objects'][0]['text'] = '器件'
            with self.assertRaises(SceneBindingError) as caught:
                bind(conflicting, work)
            self.assertEqual(caught.exception.code, 'PAGE_SCENE_COPY_DRIFT')

    def test_copy_from_another_page_cannot_be_added_as_a_reference(self):
        work = self.prepare()
        design = self.atomic_design()
        other = copy.deepcopy(design['pages'][0])
        other['id'] = 'P2'
        other['display_copy'][-1]['text'] = '另一实验仅在低温下运行。'
        design['pages'].append(other)
        value = page_scene()
        other_scene = copy.deepcopy(value['pages'][0])
        other_scene['id'] = 'P2'
        other_scene['objects'][0] = {'type': 'text', 'copy_ref': 'P2.body'}
        value['pages'].append(other_scene)
        value['pages'][0]['objects'].append({'type': 'text', 'copy_ref': 'P2.body'})
        with patch('agent.adapters.load_design', return_value=design), \
                self.assertRaises(SceneBindingError) as caught:
            bind(value, work)
        self.assertEqual(caught.exception.code, 'PAGE_SCENE_COPY_DRIFT')

    def test_same_path_submission_persists_bindings_and_builds(self):
        work = self.prepare()
        path = work/'page_scene.json'
        value = page_scene()
        page = value['pages'][0]
        page['title_ref'] = 'P1.title'
        page['take_ref'] = 'P1.take'
        del page['title'], page['take']
        write(path, value)
        job = self.job()
        runner._accept(job, runner.BY_ARTIFACT['page_scene'], 'u', 'page_scene', path)
        saved = read(path)
        self.assertIn('bindings', saved)
        self.assertEqual(validate_spec(saved, path)[0], [])
        self.assertEqual(job['checkpoints']['page_scene']['files'][str(path)], sha(path))
        build(work, self.out)
        self.assertEqual(read(self.out/'build/qa_report.json')['counts']['FAIL'], 0)

    def test_same_path_recipe_is_saved_expanded_and_builds(self):
        work = self.prepare()
        path = work/'page_scene.json'
        value = page_scene()
        value['pages'] = [{'id': 'P1', 'recipe': 'contrast',
                           'title_ref': 'P1.title', 'take_ref': 'P1.take', 'slots': {}}]
        write(path, value)
        runner._accept(self.job(), runner.BY_ARTIFACT['page_scene'], 'u', 'page_scene', path)
        page = read(path)['pages'][0]
        self.assertNotIn('recipe', page)
        self.assertTrue(page['objects'])
        build(work, self.out)
        self.assertEqual(read(self.out/'build/qa_report.json')['counts']['FAIL'], 0)

    def test_relative_nested_image_is_canonical_and_checkpointed(self):
        work = self.prepare()
        folder = work/'drafts'
        folder.mkdir()
        image = folder/'figure.png'
        Image.new('RGB', (20, 20), 'white').save(image)
        value = page_scene()
        value['pages'][0]['objects'].append({
            'id': 'group', 'type': 'group', 'box': [7, 2.2, 2, 2],
            'children': [{'id': 'figure', 'type': 'image', 'box': [0, 0, 2, 2],
                          'path': 'figure.png'}]})
        original = copy.deepcopy(value)
        canonical, _ = bind(value, work, source_dir=folder)
        obj = canonical['pages'][0]['objects'][-1]['children'][0]
        self.assertEqual(obj['path'], str(image.resolve()))
        self.assertEqual(value, original)
        path = folder/'draft.json'
        write(path, value)
        job = self.job()
        runner._accept(job, runner.BY_ARTIFACT['page_scene'], 'u', 'page_scene', path)
        record = job['checkpoints']['page_scene']
        self.assertIn(str(image.resolve()), record['files'])
        self.assertTrue(valid_record(record, 'u'))
        build(work, self.out)
        Image.new('RGB', (20, 20), 'red').save(image)
        self.assertFalse(valid_record(record, 'u'))

    def test_line_box_xywh_and_points_endpoints_consistency(self):
        from unittest.mock import patch
        from agent.page_scene import Renderer, line_endpoints
        from agent.page_scene_qa import validate_spec
        from deck_compiler.whitespace import estimate_scene_object_box

        # Horizontal & vertical lines written in standard [x, y, w, h] box form
        h_line = {'id': 'h', 'type': 'line', 'box': [1.0, 2.5, 8.0, 0.0], 'stroke': '#0B4E91'}
        v_line = {'id': 'v', 'type': 'line', 'box': [4.0, 1.2, 0.0, 4.5], 'stroke': '#0B4E91'}
        # Reversed directed arrow using explicit points=[x1, y1, x2, y2] without box
        rev_arrow = {'id': 'rev', 'type': 'line', 'points': [9.0, 5.0, 3.0, 2.0], 'arrow_end': True}
        # Line inside a group shifts both endpoints cleanly
        grp_line = {
            'id': 'grp', 'type': 'group', 'box': [1.0, 1.0, 4.0, 2.0],
            'children': [
                {'id': 'g_box', 'type': 'line', 'box': [0.5, 0.5, 2.0, 0.0]},
                {'id': 'g_pts', 'type': 'line', 'points': [3.0, 1.5, 1.0, 0.5], 'arrow_end': True},
            ],
        }
        self.assertEqual(line_endpoints(h_line), (1.0, 2.5, 9.0, 2.5))
        self.assertEqual(line_endpoints(v_line), (4.0, 1.2, 4.0, 5.7))
        self.assertEqual(line_endpoints(rev_arrow), (9.0, 5.0, 3.0, 2.0))
        # Hairline dividers do not inflate whitespace occupancy; diagonal connectors do
        self.assertIsNone(estimate_scene_object_box(h_line))
        self.assertIsNone(estimate_scene_object_box(v_line))
        self.assertEqual(estimate_scene_object_box(rev_arrow), [3.0, 2.0, 6.0, 3.0])

        spec = {
            'schema_version': '0.1',
            'deck_id': 'line-geometry',
            'provenance': {'mode': 'topic'},
            'theme': {'font': 'Microsoft YaHei', 'chrome': 'none'},
            'pages': [{'id': 'P1', 'objects': [h_line, v_line, rev_arrow, grp_line]}],
        }
        spec_path = self.out / 'line_scene.json'
        write(spec_path, spec)
        errors, _ = validate_spec(spec, spec_path)
        self.assertEqual(errors, [])

        # Render and verify connector geometry via python-pptx
        out_pptx = self.out / 'line_scene.pptx'
        renderer = Renderer(spec, spec_path)
        renderer.render_page(spec['pages'][0], 1, 1)
        renderer.save(out_pptx)
        self.assertTrue(out_pptx.is_file())

        # Out-of-bounds and zero-length lines are rejected
        bad_spec = copy.deepcopy(spec)
        bad_spec['pages'][0]['objects'] = [
            {'id': 'zero', 'type': 'line', 'box': [1.0, 1.0, 0.0, 0.0]},
            {'id': 'oob', 'type': 'line', 'points': [1.0, 1.0, 15.0, 1.0]},
        ]
        bad_errors, _ = validate_spec(bad_spec, spec_path)
        self.assertTrue(any('non-zero length' in e for e in bad_errors))
        self.assertTrue(any('outside page' in e for e in bad_errors))

    def test_chrome_logo_counted_in_structural_package_qa(self):
        work = self.out / 'chrome_logo_job' / 'work'
        work.mkdir(parents=True)
        logo = work / 'ustb_logo.png'
        Image.new('RGB', (120, 30), '#0B4E91').save(logo)
        spec = {
            'schema_version': '0.1',
            'deck_id': 'chrome-logo-qa',
            'provenance': {'mode': 'topic'},
            'theme': {
                'font': 'Microsoft YaHei',
                'chrome': 'cn-defense-section-tab',
                'chrome_options': {'logo_right': str(logo), 'section_number': '01'},
            },
            'pages': [{
                'id': 'P1',
                'title': '项目申报示例页',
                'objects': [{
                    'id': 'body_1', 'type': 'text', 'box': [0.72, 1.40, 11.80, 1.20],
                    'text': '页眉携带 logo_right 时，结构 QA 应计入页眉图片数。', 'size': 16.0, 'role': 'body',
                }],
            }],
        }
        write(work / 'page_scene.json', spec)
        build(work, self.out / 'chrome_logo_job')
        qa = read(self.out / 'chrome_logo_job/build/qa_report.json')
        self.assertEqual(qa['counts']['FAIL'], 0)

    def test_native_pdf_body_floor_matches_16pt(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from agent.page_scene_build import native_items

        class FakePage:
            width = 13.333 * 72
            height = 7.5 * 72
            chars = [{'fontname': 'MicrosoftYaHei', 'x0': 60, 'top': 120, 'x1': 400, 'bottom': 150}]

            def crop(self, bbox, strict=False):
                return SimpleNamespace(extract_text=lambda: 'Hello world body text')

        class FakePDF:
            pages = [FakePage()]

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def make_scene(size):
            return {
                'schema_version': '0.1',
                'deck_id': 'floor-test',
                'provenance': {'mode': 'topic'},
                'theme': {'font': 'Microsoft YaHei'},
                'pages': [{
                    'id': 'P1',
                    'objects': [{
                        'id': 'b1', 'type': 'text', 'box': [0.72, 1.50, 8.0, 0.80],
                        'text': 'Hello world body text', 'size': size, 'role': 'body',
                    }],
                }],
            }

        with patch('pdfplumber.open', return_value=FakePDF()):
            items_16 = native_items(self.out / 'fake.pdf', make_scene(16.0))
            items_15 = native_items(self.out / 'fake.pdf', make_scene(15.0))
        self.assertFalse(any(it['rule'] == 'PAGE_SCENE_BODY_FLOOR' for it in items_16))
        self.assertTrue(any(it['rule'] == 'PAGE_SCENE_BODY_FLOOR' and '16 pt' in it['message'] for it in items_15))

    def test_topic_scene_prompt_exposes_python_builders_and_line_contract(self):
        from agent.topic import prepare_scene
        work = self.out / 'topic_builders_work'
        work.mkdir(parents=True)
        write(work / 'page_design.json', {
            'schema_version': 'topic-1.0',
            'deck_id': 'builders-check',
            'pages': [{'id': 'P1', 'title': '测试页', 'design': '用中心环形分三展示三要素协同关系。'}],
        })
        prompt_path, task_path = prepare_scene(work, {'source_kind': 'topic', 'source': '测试', 'language': 'zh-CN'})
        prompt = read(prompt_path)
        builders = prompt['optional_design_menu']['python_builders']
        self.assertIn('three-sector-central-ring', builders['visual_anchors']['ids'])
        self.assertEqual(len(builders['visual_anchors']['ids']), 5)
        self.assertIn('phase-method-matrix', builders['layout_blocks']['highlights'])
        task_text = task_path.read_text(encoding='utf-8')
        self.assertIn('build_open_list_block', task_text)
        self.assertIn('build_visual_anchor', task_text)
        self.assertIn('points=[x1, y1, x2, y2]', task_text)
