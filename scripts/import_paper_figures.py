"""Copy the paper's current figures into the site, sized for the web and with transparent paper.

usage (from the repository root):
  python scripts/import_paper_figures.py ~/writings/project_2026_2-paper

* The two main figures are rendered from the PDFs the paper includes (overall_pipeline_serif.pdf,
  evaluation_overview_serif.pdf) to static/images/overall_pipeline.png and evaluation_overview.png.
* The representative cases of the supplementary material go to static/images/examples/<metric>/,
  under the names listed in CASES below; static/js/results_chart.js shows them under the chart.
* Every image is scaled to at most MAX_W pixels wide, and its white paper is made transparent with
  scripts/white_to_alpha.py: "diagram" mode for drawings on white, "photo" mode (only white that touches
  the border) for figures that contain camera frames, so a white car is never punched out.

Needs PyMuPDF (fitz), Pillow, numpy and scipy.
"""
import os
import subprocess
import sys

import fitz
from PIL import Image

PAPER = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/writings/project_2026_2-paper")
SRC = os.path.join(PAPER, "figure/representative_cases/processed")
OUT = "static/images"
MAX_W = 2400
ALPHA = [sys.executable, os.path.join(os.path.dirname(__file__), "white_to_alpha.py")]

MAIN = [("figure/images/overall_pipeline_serif.pdf", "overall_pipeline.png"),
        ("figure/images/evaluation_overview_serif.pdf", "evaluation_overview.png")]

# (source under representative_cases/processed, destination under static/images/examples, alpha mode)
CASES = [
    ("subject_fidelity/good7_drivedreamer2_figure_object_clean.png", "g1/good_1.png", "photo"),
    ("subject_fidelity/good11_drivedreamer2_figure_object_clean.png", "g1/good_2.png", "photo"),
    ("subject_fidelity/good15_opendwm_figure_object_clean.png", "g1/good_3.png", "photo"),
    ("subject_fidelity/bad6_dist-t_figure_object_clean_low_quality.png", "g1/bad_1.png", "photo"),
    ("subject_fidelity/bad7_dist-t_figure_object_clean_object_unrecon.png", "g1/bad_2.png", "photo"),
    ("subject_fidelity/bad11_dist-t_figure_object_clean_scene_collapse.png", "g1/bad_3.png", "photo"),
    ("subject_coherence/good9_dreamforge-dit_figure_object_clean.png", "g2/good_1.png", "photo"),
    ("subject_coherence/good12_magicdrive-v2_figure_object_clean.png", "g2/good_2.png", "photo"),
    ("subject_coherence/good14_opendwm_figure_object_clean.png", "g2/good_3.png", "photo"),
    ("subject_coherence/bad3_dist-t_figure_object_clean_disappear_at_certain_moment.png", "g2/bad_1.png", "photo"),
    ("subject_coherence/bad4_drivedreamer2_figure_object_clean_id_inconsistent.png", "g2/bad_2.png", "photo"),
    ("subject_coherence/bad8_dreamforge-dit_figure_object_clean_car_collapse.png", "g2/bad_3.png", "photo"),
    ("dd/c8_good_front_depth_filmstrip.png", "g3/good_front.png", "photo"),
    ("dd/c8_good_front_left_depth_filmstrip.png", "g3/good_front_left.png", "photo"),
    ("dd/c5_bad_front_depth_filmstrip.png", "g3/bad_front.png", "photo"),
    ("dd/c5_bad_front_right_depth_filmstrip.png", "g3/bad_front_right.png", "photo"),
    ("semantic_consistency/c14_good_front_panoseg_filmstrip.png", "g4/good_front.png", "photo"),
    ("semantic_consistency/c14_good_back_panoseg_filmstrip.png", "g4/good_back.png", "photo"),
    ("semantic_consistency/c11_bad_front_panoseg_filmstrip.png", "g4/bad_front.png", "photo"),
    ("semantic_consistency/c11_bad_front_right_panoseg_filmstrip.png", "g4/bad_front_right.png", "photo"),
    ("mapseg/good_opendwm/figure_gt.png", "c1/reference.png", "diagram"),
    ("mapseg/good_opendwm/figure_pred.png", "c1/good_1.png", "diagram"),
    ("mapseg/bad1_magicdrive-video/figure_pred.png", "c1/bad_1.png", "diagram"),
    ("mapseg/bad2_drivedreamer2/figure_pred.png", "c1/bad_2.png", "diagram"),
    ("2d/good_magicdrive-video_figure_adv_view.png", "c2/good_1.png", "photo"),
    ("2d/bad1_dist-t_figure_adv_view.png", "c2/bad_1.png", "photo"),
    ("2d/bad2_dreamforge-dit_figure_adv_view.png", "c2/bad_2.png", "photo"),
    ("3d/good1_CAM_FRONT_overlay_horizontal_xscene.png", "c3/good_1.png", "photo"),
    ("3d/bad1_CAM_FRONT_overlay_horizontal_distt.png", "c3/bad_1.png", "photo"),
    ("3d/bad2_CAM_FRONT_overlay_horizontal_opendwm.png", "c3/bad_2.png", "photo"),
    ("hallucination/good1_magicdrive-video_figure_bev_and_camera_vertical.png", "c4/good_1.png", "photo"),
    ("hallucination/bad3_dist-t_figure_bev_and_camera_vertical.png", "c4/bad_1.png", "photo"),
    ("E1/good2_opendwm_figure_camera_and_bev.png", "e1/good_1.png", "photo"),
    ("E1/bad1_dist-t_figure_camera_and_bev.png", "e1/bad_1.png", "photo"),
    ("E1/bad2_dist-t_figure_camera_and_bev.png", "e1/bad_2.png", "photo"),
    ("E2/good2_dist-t_figure_summary.png", "e2/good_1.png", "photo"),
    ("E2/bad15_dreamforge-dit_figure_summary.png", "e2/bad_1.png", "photo"),
    ("E2/bad17_dreamforge-dit_figure_summary.png", "e2/bad_2.png", "photo"),
    ("E3/good1_magicdrive-video_figure_camera_and_bev.png", "e3/good_1.png", "photo"),
    ("E3/bad5_dist-t_figure_camera_and_bev.png", "e3/bad_1.png", "photo"),
    ("E3/bad3_magicdrive-video_figure_camera_and_bev.png", "e3/bad_2.png", "photo"),
    ("footprint-overlap/good3_dreamforge-dit_figure_context_trajectory_bev_600ppi.png", "u1/good_1.png", "photo"),
    ("footprint-overlap/bad1_dreamforge-dit_figure_context_trajectory_bev_600ppi.png", "u1/bad_1.png", "photo"),
    ("footprint-overlap/bad3_dist-t_figure_context_trajectory_bev.png", "u1/bad_2.png", "photo"),
]


def save_web(im, dst):
    if im.width > MAX_W:
        im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    im.save(dst)


for pdf, name in MAIN:
    page = fitz.open(os.path.join(PAPER, pdf))[0]
    zoom = MAX_W / page.rect.width
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    dst = os.path.join(OUT, name)
    save_web(Image.frombytes("RGB", (pix.width, pix.height), pix.samples), dst)
    subprocess.run(ALPHA + ["--mode", "diagram", dst], check=True)

for src, rel, mode in CASES:
    dst = os.path.join(OUT, "examples", rel)
    save_web(Image.open(os.path.join(SRC, src)).convert("RGB"), dst)
    subprocess.run(ALPHA + ["--mode", mode, dst], check=True)
