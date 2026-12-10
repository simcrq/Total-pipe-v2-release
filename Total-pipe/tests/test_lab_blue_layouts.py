import tempfile
import unittest
from pathlib import Path

from pptx import Presentation

from agent.chrome_presets import CHROME_BY_ID, LIST_BLOCK_BY_ID, build_open_list_block, chrome_body_box
from agent.layout_search import search_layout_resources
from agent.page_scene import Renderer


class LabBlueLayoutsTests(unittest.TestCase):
    def test_chrome_and_blocks_registered(self):
        self.assertIn('cn-lab-blue', CHROME_BY_ID)
        for bid in ('layered-arch-paired-figs', 'ablation-flow-matrix', 'asymmetric-shift-compare'):
            self.assertIn(bid, LIST_BLOCK_BY_ID)

    def test_layout_search_finds_new_engineering_lab_resources(self):
        res_chrome = search_layout_resources('工科 蓝线 无结论带', kind='chrome', limit=5)
        self.assertTrue(any(r['id'] == 'cn-lab-blue' for r in res_chrome))

        res_pat = search_layout_resources('底部虚线框 上证下结', kind='pattern', limit=5)
        self.assertTrue(any(r['id'] == 'bottom-dashed-takeaway' for r in res_pat))

        res_blk = search_layout_resources('消融实验 四色行对应', kind='block', limit=5)
        self.assertTrue(any(r['id'] == 'ablation-flow-matrix' for r in res_blk))

        res_comp = search_layout_resources('仿真结果 竖虚线 公式与模型', kind='composition', limit=5)
        self.assertTrue(any(r['id'] == 'lab-hero-metrics-side-modules' for r in res_comp))

    def test_cn_lab_blue_and_three_blocks_render_cleanly(self):
        spec = {
            'schema_version': '0.1',
            'deck_id': 'test-cn-lab-blue',
            'theme': {
                'font': 'Microsoft YaHei',
                'chrome': 'cn-lab-blue',
                'chrome_options': {'org_right': '测试实验室'},
            },
            'pages': [],
        }
        body = chrome_body_box(spec, {'id': 'P1'})
        self.assertEqual(body, [0.45, 1.06, 12.433, 6.24])

        p1_objs = build_open_list_block(
            'layered-arch-paired-figs',
            body,
            sections=[
                {'tag': '制导层', 'text': '根据当前位置生成期望进场方向', 'emphasis': ['期望进场方向']},
                {'tag': '策略层', 'text': '远场预偏抵抗干扰，末端回正', 'emphasis': ['预偏', '末端回正']},
                {'tag': '执行层', 'text': '底层 PID 平滑跟踪并按接触力判定', 'emphasis': ['接触力']},
            ],
            figures=[
                {'placeholder': '图1 制导示意', 'caption': 'LOS+蟹航角'},
                {'placeholder': '图2 预偏轨迹', 'caption': '预偏进场 + 终端回切'},
                {'placeholder': '图3 速度跟踪', 'caption': 'PID控制'},
            ],
            conclusion='在海流扰动下同时处理可达性、末端姿态对准和低冲击接触',
        )
        p2_objs = build_open_list_block(
            'ablation-flow-matrix',
            body,
            steps=['输入/环境', 'LOS制导', '末端回切', '状态反馈', '安全判据'],
            columns=[
                {'title': '基线策略', 'rows': ['初始风险判断', '固定回切距离', '接触后卸载', '对地速度反馈']},
                {'title': '试验策略', 'rows': ['实时风险判断', '自适应回切', '接触前降速', '完整速度矢量反馈']},
                {'title': '经验总结', 'rows': ['冗余限制行为', '时机难以确定', '降速削弱舵效', '位置优但姿态偏']},
            ],
            conclusion='完整速度矢量前馈适合抗干扰，自适应回切适合末端收敛。',
            layout_options={'flow_caption': '二维控制逻辑', 'step_links': [(0, 0), (2, 1), (3, 3)]},
        )
        p3_objs = build_open_list_block(
            'asymmetric-shift-compare',
            body,
            left_col={
                'title': '原版的研究重点\n大范围捕获域',
                'figure': {'placeholder': '旧重点示意'},
                'items': ['适合探索极限，不适合作为主线', '计算量大，物理边界不清晰'],
            },
            right_col={
                'title': '修订后的研究重点\n末端对接效果',
                'figure': {'placeholder': '新重点流程主图'},
            },
            conclusion='研究目标：在固定船坞、已知朝向条件下研究最后 10 m 姿态调整与安全捕获',
            layout_options={
                'conclusion_emphasis': ['已知朝向条件'],
                'bottom_right_items': ['减少无意义计算', '聚焦末端控制问题', '仿真更贴近实际任务链'],
            },
        )
        spec['pages'] = [
            {'id': 'P1', 'title': '控制逻辑', 'objects': p1_objs},
            {'id': 'P2', 'title': '消融实验', 'objects': p2_objs},
            {'id': 'P3', 'title': '研究对象重新定义', 'objects': p3_objs},
            {
                'id': 'P4',
                'chrome': 'default',
                'title': '关闭顶部结论带测试',
                'take': '这条导语在 hide_take_band=True 时不应渲染',
                'hide_take_band': True,
                'objects': [{'type': 'text', 'box': [0.72, 1.8, 11.8, 0.8], 'text': '正文直接开始', 'size': 18}],
            },
        ]

        with tempfile.TemporaryDirectory() as tmp:
            out_pptx = Path(tmp) / 'lab_blue.pptx'
            spec_path = out_pptx.with_suffix('.json')
            renderer = Renderer(spec, spec_path)
            for idx, page in enumerate(spec['pages'], 1):
                renderer.render_page(page, idx, len(spec['pages']))
            renderer.save(out_pptx)
            prs = Presentation(str(out_pptx))
            self.assertEqual(len(prs.slides), 4)
            p4_texts = [s.text_frame.text for s in prs.slides[3].shapes if s.has_text_frame]
            self.assertFalse(any('不应渲染' in t for t in p4_texts))


if __name__ == '__main__':
    unittest.main()
