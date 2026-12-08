"""Layout lookup works across contexts and keeps body and chrome selectable."""

from pathlib import Path
import tempfile
import unittest

from pptx import Presentation

from agent.chrome_presets import CHROME_BY_ID, LIST_BLOCK_BY_ID, build_open_list_block
from agent.layout_search import COMPOSITIONS, PATTERNS, RESOURCE_KINDS, search_layout_resources
from agent.page_scene_qa import render_spec, validate_spec
from agent.topic import _optional_design_menu
from agent.visual_anchors import build_visual_anchor


class SharedLayoutSearchTests(unittest.TestCase):
    def test_structural_query_survives_context_words(self):
        for query in ('课题申报 团队分工', '工程评审团队分工', '组会 团队分工'):
            self.assertEqual(search_layout_resources(query, limit=1)[0]['id'],
                             'lead-credentials-role-grid')
        for query in ('课题申报 经费', '季度评审 经费'):
            self.assertEqual(search_layout_resources(query, kind='composition', limit=1)[0]['id'],
                             'phase-evidence-and-resourcing')

    def test_kinds_and_exact_ids(self):
        for identity, kind in [
            ('phase-method-matrix', 'block'),
            ('cn-defense-title-band', 'chrome'),
            ('deployment-cases-and-coverage', 'composition'),
        ]:
            self.assertEqual(search_layout_resources(identity, limit=1)[0]['kind'], kind)
            self.assertEqual(search_layout_resources(identity, kind=kind, limit=1)[0]['id'], identity)
        self.assertEqual(len(search_layout_resources(kind='block', limit=100)), len(LIST_BLOCK_BY_ID))
        self.assertEqual(len(search_layout_resources(kind='chrome', limit=100)), len(CHROME_BY_ID))

    def test_recipes_reference_existing_editable_parts(self):
        self.assertEqual(_optional_design_menu()['shared_layout_search']['composition_catalog'], COMPOSITIONS)
        for recipe in COMPOSITIONS:
            self.assertNotIn('chrome', recipe)
            self.assertFalse(set(recipe['parts']) - set(LIST_BLOCK_BY_ID) - {'image', 'shape', 'list', 'path', 'text', 'line'})


    def test_pattern_search_and_composable_options(self):
        menu = _optional_design_menu()['shared_layout_search']
        self.assertEqual(menu['pattern_catalog'], PATTERNS)
        self.assertEqual(menu['kinds'], list(RESOURCE_KINDS))
        for query, expected in [
            ('课题申报 红色圆角标签', 'group-riding-title'),
            ('工程评审 图注对齐', 'shared-figure-caption-baseline'),
            ('答辩 悬挂缩进', 'native-two-level-list'),
            ('组会 页眉空间', 'label-divider-and-first-band'),
        ]:
            self.assertEqual(search_layout_resources(query, kind='pattern', limit=1)[0]['id'], expected)
        found = search_layout_resources('骑边标牌', kind='pattern', limit=1)[0]['options']
        options = found['layout_options']
        objects = build_open_list_block(
            found['block'], [0.4, 1, 12.5, 6],
            columns=[{'title': '结构证据'}, {'title': '响应证据'}],
            layout_options=options,
        )
        self.assertTrue(any(obj.get('shape') == 'trapezoid' for obj in objects))
        found = search_layout_resources('原生列表', kind='pattern', limit=1)[0]['options']['object']
        self.assertEqual(found['type'], 'list')
        self.assertEqual(found['items'][1]['level'], 1)

    def test_new_compositions_rank_across_contexts(self):
        for query, expected in [
            ('课题申报 封面', 'mission-cover'),
            ('工程评审 双源瓶颈', 'two-bottlenecks-one-question'),
            ('季度复盘 在研', 'compare-delivered-and-in-progress'),
        ]:
            self.assertEqual(search_layout_resources(query, kind='composition', limit=1)[0]['id'], expected)

    def test_visual_anchors_render_as_native_shapes(self):
        cases = [
            ('一标题分三', 'header-branch-to-three', [0.5, 2.0, 12.3, 1.25], 4),
            ('中心圆盘', 'central-disc-with-ports', [4.95, 2.0, 3.4, 2.68], 14),
            ('四方菱形', 'four-sided-diamond-convergence', [4.76, 2.0, 3.8, 3.38], 2),
            ('中心环形分三', 'three-sector-central-ring', [5.38, 2.06, 2.58, 2.58], 3),
            ('缺边矩形', 'open-case-frame', [0.46, 2.0, 12.4, 4.25], 6),
        ]
        pages = []
        for i, (query, pattern_id, box, count) in enumerate(cases):
            hit = search_layout_resources(query, kind='pattern', limit=1)[0]
            self.assertEqual(hit['id'], pattern_id)
            objects = build_visual_anchor(hit['options']['pattern_id'], box)
            self.assertEqual(len(objects), count)
            pages.append({'id': f'anchor-{i}', 'title': query, 'chrome': 'none', 'objects': objects})
        spec = {'schema_version': '0.1', 'deck_id': 'anchors', 'provenance': {'mode': 'topic'},
                'theme': {'font': 'Microsoft YaHei'}, 'pages': pages}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / 'anchors.pptx'
            errors, _ = validate_spec(spec, root / 'anchors.json')
            self.assertEqual(errors, [])
            render_spec(spec, root / 'anchors.json', path)
            slides = Presentation(path).slides
            for slide, (_, _, _, count) in zip(slides, cases):
                self.assertEqual(len(slide.shapes), count)
                self.assertFalse(any(shape.shape_type == 13 for shape in slide.shapes))
            self.assertEqual(slides[2]._element.xml.count('<a:custGeom>'), 2)
            self.assertEqual(slides[3]._element.xml.count('<a:custGeom>'), 3)

    def test_further_batch_compositions_are_visible_to_search(self):
        for query, identity in [
            ('图证等式', 'graphic-equation-band'),
            ('共用输入带', 'shared-input-rail-four-topics'),
            ('工程评审 系统托底', 'system-t-underlay'),
            ('切角构图', 'cut-corner-support-and-main'),
        ]:
            self.assertEqual(search_layout_resources(query, kind='pattern', limit=1)[0]['id'], identity)
