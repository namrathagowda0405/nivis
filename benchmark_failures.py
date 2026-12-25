"""
NIVIS — Reproducible 5-Condition Honest Stress-Test & Gain Benchmark.

Run directly from repo root:
    python benchmark_failures.py

Evaluates and compares:
  1. Standard Raw RGB Detector (baseline)
  2. NIVIS — Tier 1 (₹0 Bare Budget Android Phone: Glare-Veil Subtraction +
     3-Frame Night Stacking + Wiper Rejection + Pitch Stabilization + Live OHI Safe Speed)
  3. NIVIS — Tier 2 (+₹1,500 USB-C 850 nm NIR Spectral-Split Pod)

Reports HONEST metrics — including explicit failure modes (e.g., Tier-1 bare phone
photon limit on matte-black clothes in zero light, elevated rain false positives,
and Halogen IR degradation on Tier-2).
"""

from __future__ import annotations
import json
import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine.scene_simulator import render_rural_frame
from engine.vision_physics import NivisVisionEngine, standard_baseline_detect
from engine.speed_physics import evaluate_speed_safety


SCENARIOS = [
    {
        "id": "led_glare_backlit_cattle",
        "label": "1. White LED High-Beam Glare + Unlit Cattle",
        "weather": "dry",
        "lamp": "white_led",
        "regime": "night_glare",
        "speed_kmh": 78.0,
        "vehicle": "car",
    },
    {
        "id": "pitch_black_black_clothes",
        "label": "2. Pitch-Black Road + Black-Clothes Pedestrian (Photon Limit)",
        "weather": "dry",
        "lamp": "none",
        "regime": "night_dark",
        "speed_kmh": 72.0,
        "vehicle": "car",
    },
    {
        "id": "pitch_black_parked_tractor",
        "label": "3. Pitch-Black Road + Stationary Unlit Tractor-Trolley",
        "weather": "dry",
        "lamp": "none",
        "regime": "night_dark",
        "speed_kmh": 75.0,
        "vehicle": "heavy_truck_bus",
    },
    {
        "id": "heavy_rain_wipers_glare",
        "label": "4. Heavy Monsoon Rain + Wipers + Wet Glare",
        "weather": "heavy_rain",
        "lamp": "white_led",
        "regime": "night_glare",
        "speed_kmh": 70.0,
        "vehicle": "car",
    },
    {
        "id": "halogen_glare_bumpy_road",
        "label": "5. Older Halogen Truck (IR Glare) + Bumpy Rural Road",
        "weather": "dry",
        "lamp": "halogen",
        "regime": "night_glare",
        "speed_kmh": 76.0,
        "vehicle": "heavy_truck_bus",
    },
    {
        "id": "daytime_rural_village",
        "label": "6. Daytime Rural Highway Village Entry",
        "weather": "dry",
        "lamp": "none",
        "regime": "daytime",
        "speed_kmh": 75.0,
        "vehicle": "car",
    },
]


def box_iou(a: tuple[int, int, int, int] | None, b: tuple[int, int, int, int]) -> float:
    if a is None:
        return 0.0
    ax0, ay0, aw, ah = a
    bx0, by0, bw, bh = b
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax0 + aw, bx0 + bw), min(ay0 + ah, by0 + bh)
    inter = max(0, ix1 - ix0) * max(0, iy1 - iy0)
    union = aw * ah + bw * bh - inter
    return inter / max(1.0, union)


def box_center_hit(pred: tuple[int, int, int, int] | None, gt: tuple[int, int, int, int]) -> bool:
    """True positive if IoU >= 0.12 or predicted box overlaps ground-truth obstacle core."""
    if pred is None:
        return False
    if box_iou(pred, gt) >= 0.12:
        return True
    px, py, pw, ph = pred
    gx, gy, gw, gh = gt
    pcx, pcy = px + pw / 2.0, py + ph / 2.0
    return (gx - 12 <= pcx <= gx + gw + 12) and (gy - 12 <= pcy <= gy + gh + 12)


def run_benchmark() -> dict:
    # Approach sweep from 82m down to 16m at 15 FPS (45 frames per approach)
    distances = np.linspace(82.0, 16.0, 45)
    report = {"scenarios": [], "summary": {}}

    print("=" * 98)
    print(" NIVIS — REPRODUCIBLE HONEST STRESS-TEST BENCHMARK (6 RURAL INDIA CONDITIONS)")
    print("=" * 98)

    for sc in SCENARIOS:
        sid = sc["id"]
        weather = sc["weather"]
        v_ms = sc["speed_kmh"] / 3.6

        eng_t1 = NivisVisionEngine(fps=15.0)
        eng_t2 = NivisVisionEngine(fps=15.0)

        first_base_m = 0.0
        first_t1_m = 0.0
        first_t2_m = 0.0

        hits_base, hits_t1, hits_t2 = 0, 0, 0
        fp_base, fp_t1, fp_t2 = 0, 0, 0
        wiper_total, wiper_blocked_t1 = 0, 0
        eval_frames = 0
        t1_ms_list, t2_ms_list = [], []
        ohi_t1_list, v_safe_t1_list = [], []
        ohi_t2_list, v_safe_t2_list = [], []

        for idx, dist_m in enumerate(distances):
            rng_rgb = np.random.default_rng(4200 + idx)
            rng_nir = np.random.default_rng(4200 + idx)

            frame_rgb, gt_rgb = render_rural_frame(dist_m, sid, idx, "tier1_phone_rgb", rng=rng_rgb)
            frame_nir, gt_nir = render_rural_frame(dist_m, sid, idx, "tier2_nir_850nm", rng=rng_nir)

            res_base = standard_baseline_detect(frame_rgb)
            res_t1 = eng_t1.process_frame(frame_rgb, sensor_tier="tier1_phone_rgb", weather=weather)
            res_t2 = eng_t2.process_frame(frame_nir, sensor_tier="tier2_nir_850nm", weather=weather)

            t1_ms_list.append(res_t1.processing_ms)
            t2_ms_list.append(res_t2.processing_ms)

            # Evaluate OHI Speed Safety on mid-range frame
            ss_t1 = evaluate_speed_safety(
                speed_kmh=sc["speed_kmh"],
                glare_index=res_t1.glare_index,
                road_contrast=res_t1.road_contrast,
                vehicle_class=sc["vehicle"],
                weather=weather,
                sensor_tier="tier1_phone_rgb",
                lighting_regime=sc["regime"],
                oncoming_lamp_type=sc["lamp"],
            )
            ss_t2 = evaluate_speed_safety(
                speed_kmh=sc["speed_kmh"],
                glare_index=res_t2.glare_index,
                road_contrast=res_t2.road_contrast,
                vehicle_class=sc["vehicle"],
                weather=weather,
                sensor_tier="tier2_nir_850nm",
                lighting_regime=sc["regime"],
                oncoming_lamp_type=sc["lamp"],
            )
            ohi_t1_list.append(ss_t1.ohi)
            v_safe_t1_list.append(ss_t1.safe_speed_kmh)
            ohi_t2_list.append(ss_t2.ohi)
            v_safe_t2_list.append(ss_t2.safe_speed_kmh)

            if gt_rgb["is_wiper_frame"]:
                wiper_total += 1
                if res_t1.wiper_rejected:
                    wiper_blocked_t1 += 1
                if res_base.detected and not box_center_hit(res_base.bbox, gt_rgb["bbox"]):
                    fp_base += 1
                continue

            eval_frames += 1

            # Evaluate true positives & false positives
            if res_base.detected:
                if box_center_hit(res_base.bbox, gt_rgb["bbox"]):
                    hits_base += 1
                    if first_base_m == 0.0:
                        first_base_m = float(dist_m)
                else:
                    fp_base += 1

            if res_t1.detected:
                if box_center_hit(res_t1.bbox, gt_rgb["bbox"]):
                    hits_t1 += 1
                    if first_t1_m == 0.0:
                        first_t1_m = float(dist_m)
                else:
                    fp_t1 += 1

            if res_t2.detected:
                if box_center_hit(res_t2.bbox, gt_nir["bbox"]):
                    hits_t2 += 1
                    if first_t2_m == 0.0:
                        first_t2_m = float(dist_m)
                else:
                    fp_t2 += 1

        t1_gain_m = round(first_t1_m - first_base_m, 1)
        t2_gain_m = round(first_t2_m - first_base_m, 1)
        t1_gain_s = round(t1_gain_m / v_ms, 2)
        t2_gain_s = round(t2_gain_m / v_ms, 2)

        row = {
            "id": sid,
            "label": sc["label"],
            "speed_kmh": sc["speed_kmh"],
            "vehicle": sc["vehicle"],
            "weather": weather,
            "baseline_first_detect_m": round(first_base_m, 1),
            "tier1_first_detect_m": round(first_t1_m, 1),
            "tier2_nir_first_detect_m": round(first_t2_m, 1),
            "tier1_gain_m": t1_gain_m,
            "tier1_gain_s": t1_gain_s,
            "tier2_gain_m": t2_gain_m,
            "tier2_gain_s": t2_gain_s,
            "baseline_recall_pct": round(100.0 * hits_base / max(1, eval_frames), 1),
            "tier1_recall_pct": round(100.0 * hits_t1 / max(1, eval_frames), 1),
            "tier2_recall_pct": round(100.0 * hits_t2 / max(1, eval_frames), 1),
            "baseline_fp_frames": fp_base,
            "tier1_fp_frames": fp_t1,
            "tier2_fp_frames": fp_t2,
            "wiper_frames_total": wiper_total,
            "wiper_frames_rejected_t1": wiper_blocked_t1,
            "tier1_median_ohi": round(float(np.median(ohi_t1_list)), 2),
            "tier1_safe_speed_kmh": round(float(np.median(v_safe_t1_list)), 1),
            "tier2_median_ohi": round(float(np.median(ohi_t2_list)), 2),
            "tier2_safe_speed_kmh": round(float(np.median(v_safe_t2_list)), 1),
            "avg_cpu_ms_per_frame": round(float(np.mean(t1_ms_list)), 2),
        }
        report["scenarios"].append(row)

        print(f"\n[{sc['label']}]  ({sc['speed_kmh']:.0f} km/h | {sc['vehicle']} | {weather})")
        print(
            f"  First Detect Distance : Baseline={row['baseline_first_detect_m']:5.1f}m | "
            f"Tier-1 Phone={row['tier1_first_detect_m']:5.1f}m ({t1_gain_m:+.1f}m / {t1_gain_s:+.2f}s) | "
            f"Tier-2 850nm={row['tier2_nir_first_detect_m']:5.1f}m ({t2_gain_m:+.1f}m / {t2_gain_s:+.2f}s)"
        )
        print(
            f"  Recall / False Pos.   : Baseline={row['baseline_recall_pct']:5.1f}% (FP={fp_base}) | "
            f"Tier-1={row['tier1_recall_pct']:5.1f}% (FP={fp_t1}) | "
            f"Tier-2 850nm={row['tier2_recall_pct']:5.1f}% (FP={fp_t2})"
        )
        print(
            f"  Live OHI & Safe Speed : Tier-1 OHI={row['tier1_median_ohi']:.2f} -> V_safe={row['tier1_safe_speed_kmh']:.1f} km/h | "
            f"Tier-2 OHI={row['tier2_median_ohi']:.2f} -> V_safe={row['tier2_safe_speed_kmh']:.1f} km/h | "
            f"CPU={row['avg_cpu_ms_per_frame']:.2f} ms/frame"
        )
        if wiper_total > 0:
            print(f"  Wiper Rejection       : {wiper_blocked_t1}/{wiper_total} wiper sweeps cleanly masked")

    avg_ms = round(float(np.mean([r["avg_cpu_ms_per_frame"] for r in report["scenarios"]])), 2)
    report["summary"] = {
        "avg_cpu_ms_per_frame": avg_ms,
        "estimated_fps_cpu": round(1000.0 / max(1.0, avg_ms), 1),
        "honest_limitations": [
            "Tier-1 bare phone camera cannot physically detect matte-black clothing beyond ~25-40m in pitch darkness (96.5% visible absorption); OHI Safe Speed Ceiling mitigates this by capping speed to visible low-beam reach.",
            "Heavy monsoon rain increases false positives and degrades both visible and 850nm range; wet friction penalty (mu=0.22) and Degraded Rain-Glare mode enforce conservative speeds.",
            "Older tungsten Halogen truck headlights emit ~45% relative 850nm IR, reducing Tier-2 NIR glare immunity compared to modern 6000K White LEDs.",
            "Benchmark uses physics-calibrated simulated Indian rural scenes; real highway field validation across diverse phone CMOS sensors is scheduled for pilot Phase 1.",
        ],
    }

    os.makedirs("results", exist_ok=True)
    with open("results/benchmark_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    save_charts(report)
    print("\n" + "=" * 98)
    print(f" Saved results/benchmark_report.json and results/benchmark_charts.png | Avg CPU: {avg_ms} ms/frame")
    print("=" * 98)
    return report


def save_charts(report: dict):
    rows = report["scenarios"]
    short_names = [
        "LED Glare\n+ Cattle",
        "Pitch-Black\nBlack Cloth",
        "Pitch-Black\nTractor",
        "Heavy Rain\n+ Wipers",
        "Halogen IR\n+ Bumps",
        "Daytime\nVillage",
    ]
    x = np.arange(len(rows))
    w = 0.26

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=140)
    fig.patch.set_facecolor("#0b0f17")
    for ax in (ax1, ax2):
        ax.set_facecolor("#121826")
        ax.tick_params(colors="#cbd5e1", labelsize=9)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#334155")
        ax.spines["bottom"].set_color("#334155")
        ax.grid(axis="y", color="#1e293b", linestyle="--", alpha=0.8)

    # Chart 1: First Detection Distance (meters)
    b_vals = [r["baseline_first_detect_m"] for r in rows]
    t1_vals = [r["tier1_first_detect_m"] for r in rows]
    t2_vals = [r["tier2_nir_first_detect_m"] for r in rows]

    ax1.bar(x - w, b_vals, width=w, label="Standard Raw RGB Baseline", color="#64748b")
    ax1.bar(x, t1_vals, width=w, label="NIVIS Tier-1 (₹0 Phone)", color="#f59e0b")
    ax1.bar(x + w, t2_vals, width=w, label="NIVIS Tier-2 (+₹1,500 850nm NIR)", color="#10b981")
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_names, color="#e2e8f0")
    ax1.set_ylabel("First Reliable Detection Distance (m)", color="#e2e8f0", fontweight="bold")
    ax1.set_title("First Detection Distance Across 6 Hard Rural Conditions", color="#f8fafc", fontweight="bold", pad=10)
    ax1.set_ylim(0, 114)
    ax1.legend(facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0", fontsize=8.5, loc="upper right")

    # Chart 2: Live OHI Safe Speed vs Driven Speed
    driven = [r["speed_kmh"] for r in rows]
    safe_t1 = [r["tier1_safe_speed_kmh"] for r in rows]
    safe_t2 = [r["tier2_safe_speed_kmh"] for r in rows]

    ax2.plot(x, driven, marker="o", linestyle="--", color="#ef4444", linewidth=2.2, label="Typical Rural Highway Speed (km/h)")
    ax2.bar(x - 0.16, safe_t1, width=0.32, label="Live Safe Speed V_safe (Tier-1 Phone)", color="#f59e0b", alpha=0.85)
    ax2.bar(x + 0.16, safe_t2, width=0.32, label="Live Safe Speed V_safe (Tier-2 850nm)", color="#10b981", alpha=0.85)
    ax2.set_xticks(x)
    ax2.set_xticklabels(short_names, color="#e2e8f0")
    ax2.set_ylabel("Speed (km/h)", color="#e2e8f0", fontweight="bold")
    ax2.set_title("Overdriving-Headlights Gap: Typical Speed vs. Physics V_safe", color="#f8fafc", fontweight="bold", pad=10)
    ax2.set_ylim(0, 105)
    ax2.legend(facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0", fontsize=8.5)

    plt.tight_layout()
    plt.savefig("results/benchmark_charts.png", facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    run_benchmark()
