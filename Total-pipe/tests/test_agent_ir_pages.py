"""Measured pages and deterministic bindings preserve scientific gates and passing work."""
import copy
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from agent import COMPONENT, adapters as a, runner
from agent.ir_pages import bind_sources, prepare_prompts
from agent.state import locate, read, save, sha, write
from agent_fixture import AgentCase
from deck_compiler.crops import verified_source
from deck_compiler.layout import compile_deck


class PageIRTests(AgentCase):
    def prepare(self):
        with patch('agent.runner.a.execute', side_effect=a.Failure(
                'INSUFFICIENT_DRAWING_SPACE', 'Synthetic test requests page authoring.', 'replan', 'deck_ir')):
            result = runner.start(str(COMPONENT/'examples/native-bullets.deck_ir.json'), str(self.out), 'en', 'group_meeting')
        work = self.out/'work'
        write(work/'story_plan.json', {'story': [{'answer': 'The calibrated response is reproducible.',
            'key_points': ['The independent control supports the observation.'], 'evidence': ['EV0001', 'EV0002']}], 'ending': {}})
        write(work/'page_design.json', {'schema_version': '1.1', 'pages': [
            {'id': 'P1', 'content_refs': ['S1.answer'], 'design': 'Draw the calibrated response.'},
            {'id': 'P2', 'content_refs': ['S1.key_points[0]'], 'design': 'Explain the independent control.'}]})
        self.job_id = result['job_id']
        self.value = read(work/'deck_ir.json')
        self.value['slides'] = [copy.deepcopy(self.value['slides'][0])]
        return work

    def page(self, work, sid, broken=False):
        value = copy.deepcopy(self.value)
        slide = value['slides'][0]
        slide['id'] = sid
        slide['semantic'].pop('evidence_refs', None)
        slide['semantic'].pop('speaker_notes', None)
        if broken:
            slide['composition'] = {'archetype': 'composite-research', 'figure_refs': [],
                'blocks': [{'id': 'wide', 'component': 'formula', 'text': '+'.join(['x']*100)}],
                'layout_tree': {'version': '1.0', 'regions': {'body': {'id': 'leaf', 'type': 'block', 'ref': 'wide'}}}}
        path = work/'pages'/(sid+'.json')
        write(path, value)
        return path

    def submit(self, path, **kwargs):
        return runner.advance(self.job_id, artifact_kind='deck_ir_page', artifact_path=str(path), **kwargs)

    def test_story_revision_reuses_ir_and_rebinds_updated_notes(self):
        from agent import incremental
        work = self.prepare()
        _, job = locate(self.job_id)
        job['checkpoints']['story'] = {'upstream': 'story-source', 'files': {}}
        deck = read(self.page(work, 'P1'))
        deck['slides'].extend(read(self.page(work, 'P2'))['slides'])
        deck = bind_sources(deck, a.load_design(work), work, work/'deck_ir.json')
        write(work/'deck_ir.json', deck)
        incremental.begin(job)
        job['revision']['changed'] = ['S1.answer']
        story = read(work/'story_plan.json')
        story['story'][0]['answer'] = 'The response is reproducible only under calibration.'
        write(work/'story_plan.json', story)
        info = incremental.descriptor(job, 'deck_ir', 'new-inputs')
        self.assertEqual(info['required_page_ids'], ['P1'])
        write(info['patch_path'], {'base': info['base'], 'pages': read(self.page(work, 'P1'))['slides']})
        runner._accept(job, runner.BY_ARTIFACT['deck_ir'], 'new-inputs', 'deck_ir', Path(info['patch_path']))
        revised = read(work/'deck_ir.json')
        self.assertEqual(revised['slides'][1], deck['slides'][1])
        self.assertIn(story['story'][0]['answer'], revised['slides'][0]['semantic']['speaker_notes'])
        self.assertNotIn('revision', job)

    def test_only_the_failed_page_is_revised_and_unchanged_pages_reuse_measurement(self):
        work = self.prepare()
        p1 = self.page(work, 'P1')
        result = self.submit(p1)
        self.assertEqual(result['page_result']['status'], 'PASS', result)
        self.assertEqual(result['page_result']['pending_pages'], ['P2'])
        cached = work/'ir_pages/P1.json'
        before = (cached.read_bytes(), cached.stat().st_mtime_ns)
        bound = read(cached)['slides'][0]['semantic']
        self.assertEqual(bound['evidence_refs'], ['EV0001', 'EV0002'])
        self.assertIn('The calibrated response is reproducible.', bound['speaker_notes'])
        with patch('deck_compiler.pipeline.compile_input', side_effect=AssertionError('Unchanged page must reuse geometry')):
            self.assertTrue(self.submit(p1)['page_result']['reused_measurement'])
        self.assertEqual(self.submit(self.page(work, 'P2', broken=True))['page_result']['status'], 'FAIL')
        self.assertEqual(before, (cached.read_bytes(), cached.stat().st_mtime_ns))
        with patch('agent.runner.a.execute', side_effect=a.Failure('TEST_STOP', 'Synthetic downstream test stop.')):
            self.submit(self.page(work, 'P2'))
        assembled = read(work/'deck_ir.json')
        self.assertEqual([s['id'] for s in assembled['slides']], ['P1', 'P2'])
        a.check_ir(assembled, design=a.load_design(work))
        self.assertEqual(before, (cached.read_bytes(), cached.stat().st_mtime_ns))

    def test_page_preflight_is_read_only_and_failure_budgets_are_per_page(self):
        from agent.ir_pages import MAX_REJECTED_REVISIONS_PER_PAGE
        work = self.prepare()
        path = self.page(work, 'P1', broken=True)
        before = (self.out/'.totalpipe/job.json').read_bytes()
        self.assertEqual(self.submit(path, preflight=True)['page_result']['status'], 'FAIL')
        self.assertEqual(before, (self.out/'.totalpipe/job.json').read_bytes())
        for i in range(MAX_REJECTED_REVISIONS_PER_PAGE):
            value = read(path)
            value['slides'][0]['semantic']['speaker_notes'] = f'Synthetic revision {i}.'
            write(path, value)
            self.assertEqual(self.submit(path)['page_result']['status'], 'FAIL')
        self.assertEqual(self.submit(path)['page_result']['status'], 'revision_limit')
        self.assertEqual(self.submit(self.page(work, 'P2'))['page_result']['status'], 'PASS')

    def test_shared_header_change_cannot_silently_restyle_cached_pages(self):
        work = self.prepare()
        self.submit(self.page(work, 'P1'))
        path = self.page(work, 'P2')
        value = read(path)
        value['theme']['accent'] = '#112233'
        write(path, value)
        result = self.submit(path)['page_result']
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('PAGE_HEADER_MISMATCH', [i.get('code') for i in result['issues']])


    def test_status_suggests_an_executable_layout_preview_for_pending_complex_pages(self):
        work = self.prepare()
        design = read(work/'page_design.json')
        design['pages'][0]['design'] = 'Compare the lines in the chart, then explain the equation.'
        write(work/'page_design.json', design)
        write(work/'ir_prompt_designed.json', {})
        _, job = locate(self.job_id)
        job.pop('last_error', None)
        save(job)
        before = (self.out/'.totalpipe/job.json').read_bytes()

        action = runner.status(self.job_id)['next_action']
        complex_page, simple_page = action['page_authoring']['pages']
        self.assertNotIn('preview_plan', simple_page)
        plan = complex_page['preview_plan']
        self.assertIn('multiple_visuals', plan['reasons'])
        self.assertEqual(plan['first_call']['tool'], 'totalpipe_advance')
        path = self.page(work, 'P1')
        self.assertEqual(plan['first_call']['arguments']['preview'],
                         {'artifact_path': str(path), 'slide_ids': ['P1'], 'mode': 'layout'})
        preview = runner.advance(**plan['first_call']['arguments'])
        self.assertEqual(preview['preview_result']['status'], 'PASS', preview)
        self.assertEqual(preview['next_action']['preview_follow_up']['type'], 'inspect_skeleton')
        self.assertEqual(before, (self.out/'.totalpipe/job.json').read_bytes())
        self.assertEqual(self.submit(path)['page_result']['status'], 'PASS')
        cached_page = runner.status(self.job_id)['next_action']['page_authoring']['pages'][0]
        self.assertTrue(cached_page['cached'])
        self.assertNotIn('preview_plan', cached_page)
        result = self.submit(self.page(work, 'P2', broken=True))
        self.assertEqual(result['page_result']['status'], 'FAIL')
        retry_page = result['next_action']['page_authoring']['pages'][1]
        self.assertIn('previous_submission_failed', retry_page['preview_plan']['reasons'])


class SourceBindingTests(AgentCase):
    def test_page_prompts_recommend_examples_by_approved_visual_intent(self):
        work = self.out/'work'
        cases = [
            ('标注论文原图曲线上的峰，右侧放读图顺序。', ('figure',), 'figure-readout'),
            ('Trace a proposed mechanism and the control that would test it.', ('graphic',), 'mechanism-hypothesis'),
            ('给出推导并解释方程的符号。', (), 'equation-explainer'),
            ({'walkthrough': '先对比两条折线，再到右侧看模型与条件。'},
             ('chart', 'formula', 'table'), 'rc-discharge-composite'),
            ('报告开场，交代讨论目标。', (), None),
        ]
        pages = [{'id': f'P{index}', 'content_refs': [], 'design': design,
                  'content_map': {'unit': {'destination': 'visible', 'carriers': [
                      {'kind': kind, 'ref': kind} for kind in kinds]}} if kinds else {}}
                 for index, (design, kinds, _) in enumerate(cases, 1)]
        with patch('runpy.run_path', side_effect=AssertionError('Recommendations must not execute example scripts')):
            prepare_prompts(work, {'schema_version': '1.3', 'pages': pages},
                            {'story': {'story': [], 'ending': {}}, 'example_lookup': {'index_path': 'index.json'}})
        for page, (_, _, expected) in zip(pages, cases):
            with self.subTest(page=page['id']):
                prompt = read(work/'ir_page_prompts'/(page['id']+'.json'))
                suggestions = prompt['example_lookup']['suggestions']
                if expected is None:
                    self.assertEqual(suggestions, [])
                    continue
                self.assertLessEqual(len(suggestions), 2)
                self.assertEqual(suggestions[0]['id'], expected)
                self.assertEqual(set(suggestions[0]), {'id', 'title', 'summary', 'script'})

    def test_page_prompt_contains_assigned_story_and_its_complete_evidence(self):
        work = self.out/'work'
        design = {'schema_version': '1.1', 'pages': [{'id': 'P1', 'content_refs': ['S1.answer'], 'design': 'Draw the mechanism.'}]}
        prompt = {'instructions': 'Complete implementation instructions.', 'story': {'story': [
            {'answer': 'The measured response changes.', 'evidence': ['EV0001', 'EV0002']},
            {'answer': 'Unrelated node.', 'evidence': ['EV0003']}]},
            'evidence': {'EV0001': 'Measurement.', 'EV0002': 'Control.', 'EV0003': 'Other.'}}
        prepare_prompts(work, design, prompt)
        pack = read(work/'ir_page_prompts/P1.json')
        self.assertEqual(pack['page_design']['items'][0]['text'], 'The measured response changes.')
        self.assertEqual(set(pack['evidence']), {'EV0001', 'EV0002'})
        self.assertEqual(len(pack['story_context']), 1)
        self.assertTrue(Path(pack['schema_path']).is_file())

    def test_inventory_paths_notes_ids_and_exact_crop_lineage_are_bound(self):
        work = self.out/'work'
        source = self.out/'evidence/sup_images/S14.png'
        source.parent.mkdir(parents=True)
        original = Image.new('RGB', (40, 30), '#123456')
        original.putpixel((12, 10), (255, 0, 0))
        original.save(source)
        cropped = self.root/'panel.png'
        original.crop((10, 5, 30, 25)).save(cropped)
        workflow = self.out/'evidence/workflow.json'
        write(workflow, {'artifacts': {'figure_assets_metadata': [
            {'asset_id': 's14', 'path': 'sup_images/S14.png'}]}})
        write(work/'evidence_pointer.json', {'workflow': str(workflow)})
        value = read(COMPONENT/'examples/native-bullets.deck_ir.json')
        value['slides'] = [value['slides'][0]]
        value['slides'][0]['id'] = 'P1'
        value['assets'] = {'panel': {'path': str(cropped), 'crop': {'source_path': 's14', 'box': [10, 5, 30, 25]}}}
        value['slides'][0]['composition']['figure_refs'] = [
            {'asset_id': 'panel', 'source_figure': 'S14a', 'caption': 'Supplementary Fig. S14a'}]
        design = {'schema_version': '1.1', '_content_bound': True, 'pages': [
            {'id': 'P1', 'figures': ['sup_images/S14.png'], 'items': []}]}
        bound = bind_sources(value, design, work, work/'page.json')
        asset = bound['assets']['panel']
        self.assertEqual(asset['source_figure'], 'S14a')
        self.assertEqual(asset['crop']['source_sha256'], sha(source))
        self.assertEqual(verified_source(asset), str(source))
        a.check_design_realization(bound, design)
        write(work/'story_plan.json', {'story': [], 'ending': {}})
        write(work/'page_design.json', {'schema_version': '1.1', 'pages': [
            {'id': 'P1', 'content_refs': [], 'figures': ['s14'], 'design': 'Show the selected panel.'}]})
        a.check_design_realization(bound, a.load_design(work))
        from agent.ir_pages import _stamp
        frozen = work/'bound.json'
        a.persist_ir(bound, work/'page.json', frozen)
        before = _stamp(frozen)
        original.putpixel((0, 0), (0, 255, 0))
        original.save(source)
        self.assertNotEqual(before, _stamp(frozen))
        original.putpixel((0, 0), (18, 52, 86))
        original.save(source)
        changed = Image.open(cropped).copy()
        changed.putpixel((2, 2), (255, 255, 255))
        changed.save(cropped)
        with self.assertRaisesRegex(ValueError, 'pixels differ'):
            verified_source(asset)
        with self.assertRaises(a.Failure):
            a.check_design_realization(bound, design)

    def test_compiler_rejects_forged_crop_even_without_page_design(self):
        source, crop = self.root/'original.png', self.root/'crop.png'
        Image.new('RGB', (40, 30), 'red').save(source)
        Image.new('RGB', (20, 20), 'blue').save(crop)
        value = read(COMPONENT/'examples/native-bullets.deck_ir.json')
        value['assets'] = {'forged': {'path': str(crop), 'source_figure': 'S14', 'crop': {
            'source_path': str(source), 'source_sha256': sha(source), 'box': [0, 0, 20, 20]}}}
        _, issues = compile_deck(value, self.root)
        self.assertTrue(any(i['severity'] == 'FAIL' and 'pixels differ' in i['message'] for i in issues))
