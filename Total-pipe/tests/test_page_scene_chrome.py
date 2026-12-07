"""Unit tests for non-AI chrome presets, authentic lab logic-driven blocks, and circle_num_outline."""
import json
import tempfile
import unittest
from pathlib import Path

from pptx import Presentation

from agent.chrome_presets import (
    CHROME_BY_ID,
    LIST_BLOCK_BY_ID,
    LOGIC_LAYOUT_CATALOG,
    VALID_CHROME_IDS,
    build_lab_crimson_showcase_spec,
    build_open_list_block,
    build_showcase_spec,
    chrome_body_box,
    recommend_layout_by_logic,
    search_chrome,
)
from agent.page_scene_qa import check_file, render_spec


class PageSceneChromeTests(unittest.TestCase):
    def test_new_chrome_presets_registered_and_searchable(self):
        for cid in ('cn-lab-crimson', 'cn-journal-club'):
            self.assertIn(cid, CHROME_BY_ID)
            self.assertIn(cid, VALID_CHROME_IDS)
            box = chrome_body_box({'theme': {'chrome': cid}}, {})
            self.assertEqual(len(box), 4)
            self.assertGreaterEqual(box[1], 1.0)
            self.assertGreater(box[3], 5.5)
        crimson_hits = [item['id'] for item in search_chrome('课题组 深红')]
        self.assertIn('cn-lab-crimson', crimson_hits)
        jc_hits = [item['id'] for item in search_chrome('文献研读 journal')]
        self.assertIn('cn-journal-club', jc_hits)

    def test_logic_layout_router_recommends_matching_blocks(self):
        self.assertGreaterEqual(len(LOGIC_LAYOUT_CATALOG), 14)
        self.assertEqual(recommend_layout_by_logic('工艺路线 参数')[0]['block'], 'process-step-spec')
        self.assertEqual(recommend_layout_by_logic('文章全貌 Problem Gap')[0]['block'], 'macro-logic-chain')
        self.assertEqual(recommend_layout_by_logic('分组文献 虚线框')[0]['block'], 'dashed-badge-groups')
        self.assertEqual(recommend_layout_by_logic('树状分类 年份')[0]['block'], 'taxonomy-branch-list')
        self.assertEqual(recommend_layout_by_logic('三栏 流程')[0]['block'], 'three-col-flow')
        self.assertEqual(recommend_layout_by_logic('左文 右侧多图 标注')[0]['block'], 'text-left-annotated-stack')
        self.assertEqual(recommend_layout_by_logic('单器件 实拍 三区图文')[0]['block'], 'banner-schematic-spec-inset')
        self.assertEqual(recommend_layout_by_logic('工艺流程图 红方框')[0]['block'], 'banner-flow-figure-steps')
        self.assertEqual(recommend_layout_by_logic('设问 多图机理 耦合')[0]['block'], 'question-panels-mechanism')

    def test_cn_lab_crimson_renders_native_gradient_footer_and_centered_title(self):
        spec = {
            'schema_version': '0.1',
            'deck_id': 'test-crimson',
            'provenance': {'mode': 'topic'},
            'theme': {'font': 'Microsoft YaHei', 'chrome': 'cn-lab-crimson'},
            'pages': [{
                'id': 'P1',
                'title': '目  录',
                'title_align': 'center',
                'chrome_options': {
                    'footer_left': '示例大学微纳实验中心',
                    'footer_mid': 'Example Nano Center',
                },
                'objects': build_open_list_block(
                    'toc-dotted-agenda', [1.8, 1.8, 9.7, 4.2],
                    items=['一、研究背景', '二、核心方法', '三、实验结果'],
                ),
            }],
        }
        with tempfile.TemporaryDirectory() as temp:
            spec_path = Path(temp) / 'scene.json'
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            report = check_file(spec_path)
            self.assertEqual(report['status'], 'PASS', report['errors'])
            out = render_spec(spec, spec_path, Path(temp) / 'out.pptx')
            slide = Presentation(str(out)).slides[0]
            xml_text = slide._element.xml
            self.assertIn('gradFill', xml_text)
            self.assertIn('B42E13', xml_text)
            self.assertIn('示例大学微纳实验中心', xml_text)
            self.assertIn('Example Nano Center', xml_text)

    def test_cn_journal_club_renders_citation_slot(self):
        spec = {
            'schema_version': '0.1',
            'deck_id': 'test-jc',
            'provenance': {'mode': 'topic'},
            'theme': {'font': 'Microsoft YaHei', 'chrome': 'cn-journal-club'},
            'pages': [{
                'id': 'P1',
                'title': '一、文献研读',
                'citation': 'Nat. Electron. 2026',
                'objects': build_open_list_block(
                    'paper-meta-brief', [0.72, 1.16, 11.89, 5.4],
                    kicker='文献信息',
                    meta='Nat. Electron. 2026 | DOI: 10.1038/example',
                    title='可重构神经形态器件架构综述',
                    items=[
                        {'text': '单器件实现逻辑与突触动态重构。'},
                        {'text': '全流程兼容后道低温集成工艺。'},
                    ],
                ),
            }],
        }
        with tempfile.TemporaryDirectory() as temp:
            spec_path = Path(temp) / 'scene.json'
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            report = check_file(spec_path)
            self.assertEqual(report['status'], 'PASS', report['errors'])
            out = render_spec(spec, spec_path, Path(temp) / 'out.pptx')
            slide = Presentation(str(out)).slides[0]
            all_text = ' '.join(sh.text for sh in slide.shapes if hasattr(sh, 'text'))
            self.assertIn('Nat. Electron. 2026', all_text)
            self.assertIn('可重构神经形态器件架构综述', all_text)

    def test_all_authentic_logic_blocks_registered_and_render_cleanly(self):
        expected_ids = (
            'crimson-tag-stack',
            'toc-dotted-agenda',
            'verification-chain',
            'paper-meta-brief',
            'three-col-method',
            'macro-logic-chain',
            'process-step-spec',
            'dashed-badge-groups',
            'taxonomy-branch-list',
            'three-col-flow',
            'top-bottom-compare',
            'text-left-annotated-stack',
            'banner-schematic-spec-inset',
            'banner-flow-figure-steps',
            'question-panels-mechanism',
        )
        for bid in expected_ids:
            self.assertIn(bid, LIST_BLOCK_BY_ID)

        spec = build_lab_crimson_showcase_spec()
        with tempfile.TemporaryDirectory() as temp:
            spec_path = Path(temp) / 'lab_crimson.json'
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            report = check_file(spec_path)
            self.assertEqual(report['status'], 'PASS', report['errors'])
            out = render_spec(spec, spec_path, Path(temp) / 'lab_crimson.pptx')
            prs = Presentation(str(out))
            self.assertEqual(len(prs.slides), 14)
            self.assertIn('circleNumDbPlain', prs.slides[3]._element.xml)
            self.assertIn('890101', prs.slides[8]._element.xml)
            self.assertIn('DAE3F3', prs.slides[1]._element.xml)

    def test_full_chrome_showcase_passes_qa_and_renders(self):
        spec = build_showcase_spec()
        with tempfile.TemporaryDirectory() as temp:
            spec_path = Path(temp) / 'all.json'
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            report = check_file(spec_path)
            self.assertEqual(report['status'], 'PASS', report['errors'])
            out = render_spec(spec, spec_path, Path(temp) / 'all.pptx')
            prs = Presentation(str(out))
            self.assertEqual(len(prs.slides), len(spec['pages']))


if __name__ == '__main__':
    unittest.main()
