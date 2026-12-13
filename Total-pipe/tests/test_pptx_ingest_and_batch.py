"""Unit tests for source_kind=pptx ingestion, optional design menu, and runner flow."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from agent.doctor import doctor
from agent.pptx_ingest import ingest_pptx
from agent.runner import advance, start


def _make_sample_pptx(path: Path) -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Slide 1: text + table
    s1 = prs.slides.add_slide(blank)
    tb = s1.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(10), Inches(1.0))
    tb.text_frame.text = 'Sample Proposal Slide 1'
    tbl = s1.shapes.add_table(2, 2, Inches(0.8), Inches(2.0), Inches(5.0), Inches(1.5)).table
    tbl.cell(0, 0).text = 'Element'
    tbl.cell(0, 1).text = 'wt.%'
    tbl.cell(1, 0).text = 'Mn'
    tbl.cell(1, 1).text = '0.95'
    s1.notes_slide.notes_text_frame.text = 'Speaker note on slide 1'

    # Slide 2: embedded image
    s2 = prs.slides.add_slide(blank)
    tb2 = s2.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(10), Inches(1.0))
    tb2.text_frame.text = 'Microstructure Figure'
    img_path = path.parent / 'sample_img.png'
    Image.new('RGB', (320, 160), '#1E40AF').save(img_path)
    s2.shapes.add_picture(str(img_path), Inches(1.0), Inches(2.0), Inches(4.0), Inches(2.0))

    prs.save(str(path))
    return path


class PptxSourceKindTests(unittest.TestCase):
    def test_doctor_supports_pptx_without_officecli(self):
        rep = doctor(source_kind='pptx')
        self.assertEqual(rep['page_mode'], 'page_scene')
        self.assertTrue(rep['can_build_editable'])

    def test_ingest_pptx_extracts_media_tables_and_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = _make_sample_pptx(tmp_path / 'draft.pptx')
            res = ingest_pptx(src, tmp_path / 'work')
            self.assertEqual(res['slide_count'], 2)
            self.assertEqual(res['total_assets'], 1)
            manifest = json.loads(Path(res['manifest_path']).read_text(encoding='utf-8'))
            self.assertEqual(manifest['slides'][0]['tables'][0][1], ['Mn', '0.95'])
            self.assertEqual(manifest['slides'][0]['notes'], 'Speaker note on slide 1')
            self.assertEqual(manifest['slides'][1]['images'][0]['width_px'], 320)
            self.assertTrue(Path(res['outline_path']).is_file())

    def test_ingest_nested_groups_preserves_content_and_image_ownership(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = _make_sample_pptx(root / 'grouped.pptx')
            prs = Presentation(src)
            shapes = prs.slides[1].shapes
            title, picture = shapes
            inner = shapes.add_group_shape([picture, title])
            caption = shapes.add_textbox(Inches(1), Inches(5), Inches(4), Inches(1))
            caption.text = 'Figure caption'
            shapes.add_group_shape([caption, inner])
            prs.save(src)

            result = ingest_pptx(src, root / 'work')
            manifest = json.loads(Path(result['manifest_path']).read_text(encoding='utf-8'))
            slide = manifest['slides'][1]
            self.assertEqual(slide['texts'], ['Microstructure Figure', 'Figure caption'])
            self.assertEqual(slide['title_guess'], 'Microstructure Figure')
            self.assertEqual([img['width_px'] for img in slide['images']], [320])
            self.assertEqual(manifest['master_or_layout_assets'], [])

    def test_end_to_end_pptx_job_auto_detect_and_optional_menu(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = _make_sample_pptx(tmp_path / 'draft.pptx')
            out = tmp_path / 'job_out'
            old_home = os.environ.get('TOTALPIPE_AGENT_HOME')
            os.environ['TOTALPIPE_AGENT_HOME'] = str(tmp_path / '.state')
            try:
                started = start(source=str(src), out_dir=str(out), source_kind='auto',
                                presentation_type='proposal', requirements='规范化美化')
                self.assertEqual(started['status'], 'waiting_agent')
                self.assertEqual(started['stage'], 'page_design')
                job_id = started['job_id']

                prompt = json.loads((out / 'work' / 'page_design_prompt.json').read_text(encoding='utf-8'))
                self.assertIn('source_pptx', prompt)
                self.assertIn('optional_design_menu', prompt)
                self.assertEqual(prompt['source_pptx']['slide_count'], 2)

                design_path = out / 'work' / 'page_design.json'
                design_path.write_text(json.dumps({
                    'schema_version': 'topic-1.0',
                    'deck_id': 'pptx-refine-test',
                    'pages': [{'id': 'P1', 'design': '顶部原生无序列表 + 下方保留原图与精炼参数表'}],
                }, ensure_ascii=False), encoding='utf-8')
                adv1 = advance(job_id, artifact_kind='page_design', artifact_path=str(design_path))
                self.assertEqual(adv1['stage'], 'page_scene')

                scene_prompt = json.loads((out / 'work' / 'page_scene_prompt.json').read_text(encoding='utf-8'))
                self.assertIn('source_pptx', scene_prompt)
                self.assertIn('optional_design_menu', scene_prompt)

                manifest = json.loads((out / 'work' / 'source_pptx_manifest.json').read_text(encoding='utf-8'))
                img_abs = manifest['slides'][1]['images'][0]['path']
                scene_path = out / 'work' / 'page_scene.json'
                scene_path.write_text(json.dumps({
                    'schema_version': '0.1',
                    'deck_id': 'pptx-refine-test',
                    'theme': {'font': 'Microsoft YaHei', 'chrome': 'cn-defense-centered'},
                    'pages': [{
                        'id': 'P1',
                        'title': '精修测试页',
                        'objects': [
                            {'type': 'list', 'box': [0.72, 1.08, 11.89, 1.60], 'size': 18,
                             'bullet_style': 'square', 'items': [{'text': '保留原图与核心数据'}]},
                            {'type': 'image', 'box': [0.72, 2.90, 5.50, 2.75], 'path': img_abs, 'fit': 'contain'},
                        ],
                    }],
                }, ensure_ascii=False), encoding='utf-8')
                adv2 = advance(job_id, artifact_kind='page_scene', artifact_path=str(scene_path))
                self.assertEqual(adv2['status'], 'candidate_ready')
                self.assertTrue(Path(adv2['candidate']).is_file())
            finally:
                if old_home is None:
                    os.environ.pop('TOTALPIPE_AGENT_HOME', None)
                else:
                    os.environ['TOTALPIPE_AGENT_HOME'] = old_home


if __name__ == '__main__':
    unittest.main()
