"""PageScene pipeline integration: design binding, stage graph, build and MCP surface."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pptx import Presentation

from agent import runner
from agent import runner as agent_runner
from agent.page_scene_binding import SceneBindingError, bind, copy_bindings
from agent.page_scene_build import build as build_scene
from agent.state import read, sha, write
from agent_fixture import AgentCase, workflow


def page_design():
    return {
        'schema_version': '1.0',
        'deck_id': 'scene-integration',
        'setting': {'audience': 'peers', 'occasion': 'group-meeting', 'reading': 'spoken'},
        'pages': [{
            'id': 'P1',
            'title': '一个器件完成两类功能',
            'take': '同一固定拓扑同时承载数字与模拟功能。',
            'claim': 'c',
            'items': [{'id': 'observation', 'source': 'S1.answer',
                       'text': '固定拓扑在两种偏置下保持功能。', 'evidence': ['EV0001']}],
            'design': 'One device photo and one short conclusion.',
        }],
    }


def page_scene(title='一个器件完成两类功能', take='同一固定拓扑同时承载数字与模拟功能。'):
    return {
        'schema_version': '0.1',
        'deck_id': 'scene-integration',
        'theme': {'font': 'Microsoft YaHei'},
        'pages': [{
            'id': 'P1',
            'title': title,
            'take': take,
            'objects': [
                {'id': 'body', 'type': 'text', 'role': 'body', 'box': [0.8, 2.2, 6.0, 0.7],
                 'text': '固定拓扑在两种偏置下保持功能。', 'size': 18},
            ],
        }],
    }


class PageScenePipelineTests(AgentCase):
    def test_cached_cropped_image_and_uncached_native_chart_survive_rebuild(self):
        from agent.page_scene import Renderer
        from agent.page_scene_cache import render_pages
        from PIL import Image
        work = self.out/'work'
        work.mkdir(parents=True)
        Image.new('RGB', (64, 32), 'blue').save(work/'wide.png')
        scene = page_scene()
        scene['pages'][0]['objects'] = [
            {'type': 'image', 'path': 'wide.png', 'fit': 'cover', 'box': [1, 3, 2, 2]}]
        scene['pages'].append({'id': 'P2', 'objects': [
            {'type': 'chart', 'series': [{'name': 'A', 'values': [1, 3]}], 'box': [1, 3, 6, 3]}]})
        for expected in ([], ['P1']):
            renderer = Renderer(scene, work/'page_scene.json')
            stats = render_pages(renderer, work/'.page_scene_cache')
            self.assertEqual(stats['reused'], expected)
            renderer.save(work/'result.pptx')
            slides = Presentation(work/'result.pptx').slides
            self.assertEqual([s.image.size for s in slides[0].shapes if hasattr(s, 'image')], [(32, 32)])
            self.assertEqual([s.chart.series[0].values for s in slides[1].shapes if s.has_chart],
                             [(1, 3)])

    def test_figure_context_reaches_design_and_scene_prompts(self):
        from agent import adapters, page_scene_binding
        work = self.prepare_design()
        context = {'image_line': 9, 'caption_line': 10, 'caption_excerpt': 'Fig. 1 | Device',
                   'mention_lines': [5, 17]}
        flow = workflow()
        flow['artifacts'] = {'figure_assets_metadata': [
            {'asset_id': 'a.png', 'path': 'a.png', 'figure_context': context},
            {'asset_id': 'b.png', 'path': 'b.png'}]}
        write(self.out/'workflow.json', flow)
        write(work/'normalized_content.json', {'slide_briefs': []})
        request = {'out_dir': str(self.out), 'language': 'zh', 'requirements': '',
                   'presentation_type': 'group_meeting', 'source_kind': 'markdown'}
        adapters.execute('page_design', {'request': request})
        page_scene_binding.prepare(work, request)
        for name in ('page_design_prompt.json', 'page_scene_prompt.json'):
            figures = read(work/name)['figures']
            self.assertEqual(figures[0]['figure_context'], context)
            self.assertNotIn('figure_context', figures[1])

    def test_resume_interrupted_build_and_recompile_changed_dependencies(self):
        from agent.page_scene import Renderer
        from PIL import Image
        work = self.out/'work'
        scene = page_scene()
        scene['bindings'] = {'heading': 'Original'}
        first = scene['pages'][0]
        first['notes'] = 'Speaker notes'
        first['objects'].append({'id': 'pic', 'type': 'image', 'path': 'test.png',
                                 'box': [8, 3, 2, 2]})
        scene['pages'].append(dict(page_scene()['pages'][0], id='P2', title_ref='heading'))
        write(work/'page_scene.json', scene)
        Image.new('RGB', (32, 32), 'red').save(work/'test.png')
        calls = []
        original = Renderer.render_page

        def tracked(renderer, page, index, total):
            calls.append(index)
            if calls == [1, 2]:
                raise InterruptedError
            original(renderer, page, index, total)

        with patch.object(Renderer, 'render_page', tracked):
            with self.assertRaises(InterruptedError):
                build_scene(work, self.out)
            build_scene(work, self.out)
            self.assertEqual(calls, [1, 2, 2])
            scene['bindings']['heading'] = 'Updated'
            scene['provenance'] = {'design_sha256': 'changed'}
            write(work/'page_scene.json', scene)
            build_scene(work, self.out)
            self.assertEqual(calls, [1, 2, 2, 2])
            Image.new('RGB', (32, 32), 'blue').save(work/'test.png')
            build_scene(work, self.out)
            self.assertEqual(calls, [1, 2, 2, 2, 1])
            (work/'.page_scene_cache/2.json').write_text('broken')
            build_scene(work, self.out)
            self.assertEqual(calls, [1, 2, 2, 2, 1, 2])
            build_scene(work, self.out)
            self.assertEqual(len(calls), 6)
        slides = Presentation(self.out/'build/candidate.pptx').slides
        self.assertEqual(slides[0].notes_slide.notes_text_frame.text, 'Speaker notes')
        self.assertIn('Updated', [s.text for s in slides[1].shapes if s.has_text_frame])
        self.assertEqual([s.image.blob for s in slides[0].shapes if hasattr(s, 'image')],
                         [(work/'test.png').read_bytes()])

    def prepare_design(self):
        work = self.out/'work'
        write(work/'page_design.json', page_design())
        write(work/'story_plan.json', {'story': [{'answer': '固定拓扑在两种偏置下保持功能。',
                                                   'evidence': ['EV0001']}]})
        write(work/'evidence_pointer.json', {'workflow': str(self.out/'workflow.json')})
        write(self.out/'workflow.json', workflow())
        return work

    def test_bind_uses_approved_title_evidence_and_rejects_new_numbers(self):
        work = self.prepare_design()
        canonical, report = bind(page_scene(title='一个器件完成两类功能',
                                            take='同一固定拓扑同时承载数字与模拟功能。'),
                                 work, source_dir=work)
        page = canonical['pages'][0]
        self.assertEqual(page['title_ref'], 'P1.title')
        self.assertEqual(page['take_ref'], 'P1.take')
        self.assertEqual(page['evidence_refs'], ['EV0001'])
        self.assertEqual(report['pages'][0]['required_copy'], [])
        with self.assertRaises(SceneBindingError) as caught:
            bind(page_scene(title='一个器件完成两类功能 777',
                            take='同一固定拓扑同时承载数字与模拟功能。'), work, source_dir=work)
        self.assertEqual(caught.exception.code, 'PAGE_SCENE_COPY_DRIFT')
        with self.assertRaises(SceneBindingError) as caught:
            bind(page_scene(title='一个器件完成两类功能',
                            take='同一固定拓扑同时承载数字与模拟功能。999'), work, source_dir=work)
        self.assertIn(caught.exception.code, ('PAGE_SCENE_COPY_DRIFT', 'PAGE_SCENE_NUMBER_UNBOUND'))

    def test_copy_bindings_include_page_aliases_and_legacy_title(self):
        canonical = copy_bindings(page_design())
        self.assertEqual(canonical['P1.title'], '一个器件完成两类功能')
        self.assertEqual(canonical['P1.take'], '同一固定拓扑同时承载数字与模拟功能。')

    def test_recipe_page_expands_before_binding(self):
        work = self.prepare_design()
        design = page_design()
        approved = design['pages'][0]
        approved['section'] = '01 · TEST'
        approved['display_copy'] = [
            {'id': 'heading', 'role': 'title', 'text': approved['title']},
            {'id': 'message', 'role': 'takeaway', 'text': approved['take']},
            *[{'id': f'label-{index}', 'role': 'label', 'text': text}
              for index, text in enumerate(('DIGITAL', '固定拓扑', '两种偏置',
                                            'ANALOG', '保持功能', '可逆',
                                            '关键：同一电路承载两类功能'))],
        ]
        write(work/'page_design.json', design)
        value = {
            'schema_version': '0.1', 'deck_id': 'scene-integration',
            'theme': {'font': 'Microsoft YaHei'},
            'pages': [{
                'id': 'P1', 'recipe': 'contrast', 'section': '01 · TEST',
                'title_ref': 'P1.title', 'take_ref': 'P1.take',
                'slots': {
                    'left': {'head': 'DIGITAL',
                             'items': [{'text': '固定拓扑'}, {'text': '两种偏置'}]},
                    'right': {'head': 'ANALOG',
                              'items': [{'text': '保持功能'}, {'text': '可逆'}]},
                    'key': '关键：同一电路承载两类功能',
                },
            }],
        }
        canonical, report = bind(value, work, source_dir=work)
        page = canonical['pages'][0]
        self.assertEqual(page['title'], '一个器件完成两类功能')
        self.assertEqual(page['take'], '同一固定拓扑同时承载数字与模拟功能。')
        self.assertTrue(any(obj.get('type') == 'list' for obj in page['objects']))
        self.assertEqual(report['pages'][0]['title'], '一个器件完成两类功能')

    def test_atomic_display_copy_carriers_must_be_bound(self):
        design = {
            'schema_version': '1.3', 'deck_id': 'atomic',
            'pages': [{
                'id': 'P1',
                'display_copy': [
                    {'id': 'p1-title', 'role': 'title', 'text': '一个器件完成两类功能',
                     'source_refs': ['C1']},
                    {'id': 'p1-take', 'role': 'takeaway', 'text': '同一固定拓扑同时承载数字与模拟功能。',
                     'source_refs': ['C1']},
                    {'id': 'p1-body', 'role': 'body', 'text': '固定拓扑在两种偏置下保持功能。',
                     'source_refs': ['C1']},
                ],
                'content_map': {'C1': {'destination': 'visible', 'carriers': [
                    {'kind': 'copy', 'ref': 'p1-title'},
                    {'kind': 'copy', 'ref': 'p1-take'},
                    {'kind': 'copy', 'ref': 'p1-body'},
                ]}},
                'items': [{'source': 'C1', 'evidence': ['EV0001'], 'text': '固定拓扑在两种偏置下保持功能。'}],
            }],
        }
        value = page_scene()
        value['pages'][0]['title_ref'] = 'P1.title'
        value['pages'][0]['take_ref'] = 'P1.take'
        value['pages'][0].pop('title')
        value['pages'][0].pop('take')
        value['pages'][0]['objects'][0]['copy_ref'] = 'P1.p1-body'
        value['pages'][0]['objects'][0].pop('text')
        with patch('agent.adapters.load_design', return_value=design):
            canonical, report = bind(value, self.out/'work', source_dir=self.out/'work')
        self.assertEqual(canonical['pages'][0]['evidence_refs'], ['EV0001'])
        self.assertEqual(report['pages'][0]['required_copy'],
                         ['p1-body', 'p1-take', 'p1-title'])
        missing = json.loads(json.dumps(value))
        missing['pages'][0]['objects'] = []
        with patch('agent.adapters.load_design', return_value=design), \
                self.assertRaises(SceneBindingError) as caught:
            bind(missing, self.out/'work', source_dir=self.out/'work')
        self.assertEqual(caught.exception.code, 'PAGE_SCENE_COPY_MISSING')

    def test_stage_graph_skips_deck_ir_and_runs_scene_before_build(self):
        work = self.out/'work'
        work.mkdir(parents=True)
        names = ['queries', 'evidence', 'story_prompt', 'story', 'scientific_review', 'rpa',
                 'page_design', 'page_review', 'page_scene']
        checkpoints = {}
        for index, name in enumerate(names):
            path = work/('checkpoint-%d.json' % index)
            write(path, {'stage': name})
            checkpoints[name] = {'upstream': 'u', 'files': {str(path.resolve()): sha(path)}}
        job = {'request': {'source': str(self.source), 'out_dir': str(self.out), 'language': 'zh',
                           'presentation_type': 'group_meeting', 'source_kind': 'markdown',
                           'page_mode': 'page_scene'},
               'inputs': {'model': 'test-model', 'reasoning_effort': 'max', 'selected_by_user': True},
               'checkpoints': checkpoints, 'attempts': {}}
        with patch.object(runner, 'dependency', return_value='u'):
            self.assertEqual(runner.current(job)[0]['id'], 'build')
            job['checkpoints'].pop('page_scene')
            self.assertEqual(runner.current(job)[0]['id'], 'page_scene')

    def test_accept_binds_scene_and_checkpoints_images(self):
        work = self.prepare_design()
        draft = work/'draft.json'
        write(draft, page_scene())
        job = {'job_id': 'a'*32,
               'request': {'out_dir': str(self.out), 'source': str(self.source), 'language': 'zh',
                           'presentation_type': 'group_meeting', 'source_kind': 'markdown',
                           'page_mode': 'page_scene'},
               'checkpoints': {}, 'inputs': {}, 'attempts': {}}
        runner._accept(job, runner.BY_ARTIFACT['page_scene'], 'u', 'page_scene', draft)
        canonical = read(work/'page_scene.json')
        self.assertEqual(canonical['pages'][0]['title_ref'], 'P1.title')
        self.assertEqual(canonical['pages'][0]['evidence_refs'], ['EV0001'])
        self.assertIn(str((work/'page_scene.json').resolve()), job['checkpoints']['page_scene']['files'])

    def test_one_page_scene_builds_native_candidate_and_package_qa(self):
        work = self.out/'work'
        work.mkdir(parents=True)
        write(work/'page_scene.json', page_scene())
        paths = build_scene(work, self.out)
        self.assertTrue((self.out/'build/candidate.pptx').is_file())
        self.assertEqual(len(Presentation(str(self.out/'build/candidate.pptx')).slides), 1)
        qa = read(self.out/'build/qa_report.json')
        self.assertEqual(qa['status'], 'PASS', qa)
        self.assertEqual(qa['checks']['backend'], 'page_scene')
        self.assertTrue(qa['checks']['structural'])
        self.assertEqual(qa['counts']['FAIL'], 0)
        self.assertTrue(any(path.name == 'page_scene.json' for path in paths))

    def test_full_scene_job_reaches_candidate_ready_without_deck_ir_or_officecli(self):
        work = self.prepare_design()
        names = ['queries', 'evidence', 'story_prompt', 'story', 'scientific_review', 'rpa',
                 'page_design', 'page_review']
        checkpoints = {}
        for index, name in enumerate(names):
            path = work/('checkpoint-%d.json' % index)
            write(path, {'stage': name})
            checkpoints[name] = {'upstream': 'u', 'files': {str(path.resolve()): sha(path)}}
        job = {'schema_version': 1, 'job_id': 'b'*32, 'created_at': '2026-01-01T00:00:00+00:00',
               'request': {'source': str(self.source), 'out_dir': str(self.out), 'language': 'zh',
                           'presentation_type': 'group_meeting', 'source_kind': 'markdown',
                           'requirements': '', 'page_mode': 'page_scene', 'supplement': 'off',
                           'explain_viz_mode': 'auto'},
               'inputs': {'model': 'test-model', 'reasoning_effort': 'max', 'selected_by_user': True},
               'checkpoints': checkpoints, 'attempts': {}}
        from agent.state import save
        save(job)
        write(runner.home()/'jobs'/(job['job_id']+'.json'), {'out_dir': str(self.out)})
        with patch.object(runner, 'dependency', return_value='u'):
            waiting = runner.advance(job['job_id'])
            self.assertEqual(waiting['stage'], 'page_scene', waiting)
            self.assertEqual(waiting['next_action']['reason'], 'PAGE_SCENE_REQUIRED')
            draft = work/'draft.json'
            write(draft, page_scene())
            ready = runner.advance(job['job_id'], artifact_kind='page_scene', artifact_path=str(draft))
        self.assertEqual(ready['status'], 'candidate_ready', ready)
        self.assertEqual(ready['qa']['counts']['FAIL'], 0)
        self.assertTrue((self.out/'build/candidate.pptx').is_file())
        self.assertFalse((self.out/'work/deck_ir.json').exists())

    def test_mcp_exposes_page_mode_artifact_and_scene_preview(self):
        from agent.mcp_server import transport
        start = transport.TOOLS['totalpipe_start']['inputSchema']
        advance = transport.TOOLS['totalpipe_advance']['inputSchema']
        self.assertIn('page_mode', start['properties'])
        self.assertIn('page_scene', start['properties']['page_mode']['enum'])
        self.assertIn('page_scene', advance['properties']['artifact_kind']['enum'])
        self.assertIn('scene_preview', advance['properties'])
        self.assertIn('artifact_path', advance['properties']['scene_preview']['required'])


if __name__ == '__main__':
    unittest.main()
