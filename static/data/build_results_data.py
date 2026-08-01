#!/usr/bin/env python3
"""Build static/js/results_data.js from the CSV copies in static/data/source.

The CSVs are verbatim copies of the paper repo's plot/source tables; the
aggregation rules mirror plot/plot_all_metrics.py (E1 averages the complete-
scene rate over rho in {0.5, 1, 2, 4} m; E2/E3 use the rho = 2 m slice).

Usage: python3 build_results_data.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "source"
OUTPUT = Path(__file__).resolve().parent.parent / "js" / "results_data.js"

MODELS = [
    ("MagicDrive", "magicdrive"),
    ("MagicDrive-V2", "magicdrive-v2"),
    ("X-Scene", "x-scene"),
    ("OpenDWM", "opendwm"),
    ("DiST-4D", "dist-t"),
    ("DreamForge", "dreamforge-dit"),
    ("DriveDreamer-2", "drivedreamer2"),
]
SPLITS = ["Overall", "Other as attacker", "Ego as attacker"]
SPLIT_ALIASES = {
    "Other attacker": "Other as attacker",
    "Ego attacker": "Ego as attacker",
    "Original (GT)": "Original",
}


def rows(name: str) -> list[dict[str, str]]:
    with open(SOURCE / name, newline="") as fh:
        return list(csv.DictReader(fh))


def num(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    return float(value)


def read_pair(name: str, secondary: str, metric: str | None = None):
    """Wide headline table -> {split: {all: [...], sec: [...]}} + original."""
    data: dict[str, dict[str, list[float | None]]] = {}
    original: list[float | None] = []
    for row in rows(name):
        if metric is not None and row.get("metric") != metric:
            continue
        split = SPLIT_ALIASES.get(row["split"], row["split"])
        alls = [num(row.get(f"{key}__all")) for _, key in MODELS]
        secs = [num(row.get(f"{key}__{secondary}")) for _, key in MODELS]
        if split == "Original":
            original = alls
        else:
            data[split] = {"all": alls, "sec": secs}
    return data, original


def read_single(name: str):
    data: dict[str, list[float | None]] = {}
    original: list[float | None] = []
    for row in rows(name):
        split = SPLIT_ALIASES.get(row["split"], row["split"])
        vals = [num(row.get(f"{key}__all", row.get(key))) for _, key in MODELS]
        if split == "Original":
            original = vals
        else:
            data[split] = vals
    return data, original


def read_generation(metric_key: str):
    """Long-format G3/G4 table. NOTE: the CSV's metric_key g3 holds TSCS
    (paper G4) and g4 holds DD (paper G3)."""
    data: dict[str, list[float | None]] = {}
    original: list[float | None] = []
    for split in SPLITS + ["Original"]:
        values: dict[str, float] = {}
        for row in rows("generation_g3_g4_aggregated.csv"):
            if row["metric_key"] != metric_key:
                continue
            row_split = "Original" if row["row_id"] == "original" else SPLIT_ALIASES.get(row["split"], row["split"])
            if row_split == split:
                values[row["model"]] = float(row["value"])
        vals = [values.get(key) for _, key in MODELS]
        if split == "Original":
            original = vals
        else:
            data[split] = vals
    return data, original


def read_event(name: str, rhos: list[float]):
    """Event table -> mean over the requested rho thresholds per split."""
    per_rho: dict[str, dict[float, list[float]]] = {}
    for row in rows(name):
        split = SPLIT_ALIASES.get(row["split"], row["split"])
        rho = float(row["rho_m"])
        if rho not in rhos:
            continue
        per_rho.setdefault(split, {})[rho] = [float(row[key]) for _, key in MODELS]
    data = {}
    for split, slices in per_rho.items():
        assert len(slices) == len(rhos), f"{name}: missing rho slices for {split}"
        data[split] = [
            round(sum(slices[r][i] for r in rhos) / len(rhos), 4)
            for i in range(len(MODELS))
        ]
    return data


def pack_pair(data, original, labels):
    return {
        "series": [
            {"label": labels[0], "values": {s: data[s]["all"] for s in SPLITS}},
            {"label": labels[1], "values": {s: data[s]["sec"] for s in SPLITS}},
        ],
        "reference": original or None,
    }


def pack_single(data, original, label):
    return {
        "series": [{"label": label, "values": {s: data[s] for s in SPLITS}}],
        "reference": original or None,
    }


def main() -> None:
    metrics: dict[str, dict] = {}

    d, o = read_pair("headline_subject_fidelity.csv", "adv")
    metrics["g1"] = {
        "code": "G1", "name": "Subject Fidelity", "unit": "Score",
        "higherBetter": True,
        "desc": "Instance-level visual realism of generated objects, scored by class-specific ViT classifiers pretrained on real data.",
        **pack_pair(d, o, ["All vehicles", "Adversarial vehicle"]),
    }

    d, o = read_pair("headline_subject_coherence.csv", "adv")
    metrics["g2"] = {
        "code": "G2", "name": "Subject Coherence", "unit": "Score",
        "higherBetter": True,
        "desc": "Temporal persistence of object identity, measured by cross-frame similarity of re-identification features.",
        **pack_pair(d, o, ["All vehicles", "Adversarial vehicle"]),
    }

    d, o = read_generation("g4")  # CSV key g4 = Depth Discrepancy = paper G3
    metrics["g3"] = {
        "code": "G3", "name": "Depth Discrepancy", "unit": "DD",
        "higherBetter": False,
        "desc": "Geometric integrity over time: mean DINOv2 embedding distance between consecutive Depth Anything V2 depth maps.",
        **pack_single(d, o, "Corner cases"),
    }

    d, o = read_generation("g3")  # CSV key g3 = TSCS = paper G4
    metrics["g4"] = {
        "code": "G4", "name": "Semantic Consistency", "unit": "TSCS",
        "higherBetter": True,
        "desc": "Temporal stability of scene semantics from per-frame SegFormer segmentation masks.",
        **pack_single(d, o, "Corner cases"),
    }

    d, o = read_single("headline_mapseg_miou.csv")
    metrics["c1"] = {
        "code": "C1", "name": "Map Layout Alignment", "unit": "mIoU",
        "higherBetter": True,
        "desc": "BEV map predicted by BEVFormer from the generated views, compared against the map in the control condition.",
        **pack_single(d, o, "Corner cases"),
    }

    d, o = read_pair("headline_det2d_map.csv", "adv")
    metrics["c2"] = {
        "code": "C2", "name": "2D Object Alignment", "unit": "mAP",
        "higherBetter": True,
        "desc": "Whether controlled traffic participants are rendered at their intended image-plane locations (YOLO11s detections vs. projected 3D control boxes, IoDet matching).",
        **pack_pair(d, o, ["All vehicles", "Adversarial vehicle"]),
    }

    d, o = read_pair("headline_det3d_map.csv", "adv")
    metrics["c3_1"] = {
        "code": "C3.1", "name": "Object Realization Score", "unit": "ORS",
        "higherBetter": True,
        "desc": "Mean average precision of BEVFormer 3D detections, treating the specified 3D control boxes as ground truth.",
        **pack_pair(d, o, ["All vehicles", "Adversarial vehicle"]),
    }

    d, o = read_pair("headline_det3d_quality.csv", "adv", metric="Average Quality")
    metrics["c3_2"] = {
        "code": "C3.2", "name": "Realized Object Quality Score", "unit": "ROQS",
        "higherBetter": True,
        "desc": "How closely realized objects follow the specified geometry, motion, and attributes.",
        **pack_pair(d, o, ["All vehicles", "Adversarial vehicle"]),
    }

    d, o = read_pair("headline_hallucination.csv", "critical")
    metrics["c4"] = {
        "code": "C4", "name": "Hallucination", "unit": "FP / frame",
        "higherBetter": False,
        "desc": "Traffic participants that appear in the generated video but are absent from the control condition (in the drivable area; critical = within 10 m of the ego vehicle).",
        **pack_pair(d, o, ["All regions", "Within 10 m of ego"]),
    }

    metrics["e1"] = {
        "code": "E1", "name": "Progression Correctness", "unit": "Mean realization rate",
        "higherBetter": True, "axisMax": 1.0,
        "desc": "A scene counts as correct only when the adversarial vehicle is recovered at every key frame; mean over matching thresholds ρ ∈ {0.5, 1, 2, 4} m.",
        "series": [{"label": "Corner cases", "values": read_event("event_level_complete_scene_rate_allrho.csv", [0.5, 1.0, 2.0, 4.0])}],
        "reference": None,
    }

    metrics["e2"] = {
        "code": "E2", "name": "Event Type Correctness", "unit": "Correct rate",
        "higherBetter": True, "axisMax": 1.0,
        "desc": "Whether the generated video renders the same contact type (front / rear / side) as the control condition (ρ = 2 m).",
        "series": [{"label": "Corner cases", "values": read_event("event_level_collision_type_allrho.csv", [2.0])}],
        "reference": None,
    }

    metrics["e3"] = {
        "code": "E3", "name": "Severity Deviation", "unit": "Deviation",
        "higherBetter": False,
        "desc": "Combined relative error of inter-vehicle distance and closing speed vs. the specified severity, over completely recovered scenes (ρ = 2 m).",
        "series": [{"label": "Corner cases", "values": read_event("event_level_severity_allrho.csv", [2.0])}],
        "reference": None,
    }

    d, o = read_pair("headline_footprint_overlap_ads_mean.csv", "adv")
    metrics["u1"] = {
        "code": "U1", "name": "Risk Unawareness", "unit": "Cumulative overlap area (m²)",
        "higherBetter": False,
        "desc": "Cumulative BEV footprint overlap between the ego and adversarial vehicles along the ADS-planned trajectory, averaged over UniAD, SparseDrive, and DiffusionDrive.",
        "series": [{"label": "Corner cases", "values": {s: d[s]["sec"] for s in SPLITS}}],
        "reference": o or None,
    }

    payload = {
        "models": [name for name, _ in MODELS],
        "splits": SPLITS,
        "dimensions": [
            {"key": "G", "name": "Generation Quality", "color": "#2a78d6", "metrics": ["g1", "g2", "g3", "g4"]},
            {"key": "C", "name": "Controllability", "color": "#1baf7a", "metrics": ["c1", "c2", "c3_1", "c3_2", "c4"]},
            {"key": "E", "name": "Critical Event Realization", "color": "#eda100", "metrics": ["e1", "e2", "e3"]},
            {"key": "U", "name": "ADS Functional Utility", "color": "#b5779c", "metrics": ["u1"]},
        ],
        "metrics": metrics,
    }

    OUTPUT.write_text(
        "// Auto-generated by static/data/build_results_data.py from the CSV\n"
        "// copies in static/data/source (verbatim from the paper repo's plot/source).\n"
        "// Do not edit by hand.\n"
        "const WORLDCORNER_DATA = " + json.dumps(payload, indent=2) + ";\n"
    )
    print(f"Wrote {OUTPUT} ({OUTPUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
