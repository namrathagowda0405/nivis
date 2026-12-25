"""
Physics-Calibrated Indian Rural Highway Scene Generator (for reproducible headless testing
and benchmarking across visible RGB vs. 850 nm NIR spectral channels).

Physically grounded optical model:
  - True inverse-square low-beam asphalt illumination: beyond ~42m in pitch darkness,
    visible asphalt luminance drops near sensor noise floor (~8-11 luma).
  - Matte-black Indian cotton / cattle: rho_vis = 0.035 (invisible against dark asphalt
    beyond ~35m in visible RGB -> true Photon Limit!), rho_850nm = 0.58 (bright in 850nm NIR!).
  - Oncoming 6000K White LED vs. Older Tungsten Halogen:
      * White LED: strong 420-700nm glare, <3% emission at 850nm.
      * Halogen: strong visible glare AND ~46% relative 850nm IR glare!
  - Heavy monsoon rain streaks + periodic windshield wiper sweeps + rural pothole bounce.
"""

from __future__ import annotations
import math
import numpy as np


def render_rural_frame(
    distance_m: float,
    scenario: str,
    frame_idx: int,
    sensor_tier: str = "tier1_phone_rgb",
    width: int = 320,
    height: int = 180,
    rng: np.random.Generator | None = None,
) -> tuple[np.ndarray, dict]:
    if rng is None:
        rng = np.random.default_rng(1000 + frame_idx)

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    horizon_y = height * 0.42
    vanish_x = width * 0.50

    # Rural pothole vertical pitch bounce
    pitch_jitter = 0
    if scenario == "halogen_glare_bumpy_road":
        pitch_jitter = int(round(5.0 * math.sin(frame_idx * 1.15) + rng.normal(0, 1.2)))
        horizon_y += pitch_jitter

    img = np.zeros((height, width), dtype=np.float32)

    is_day = scenario == "daytime_rural_village"
    is_rain = scenario == "heavy_rain_wipers_glare"
    has_led_glare = scenario in ("led_glare_backlit_cattle", "heavy_rain_wipers_glare")
    has_halogen_glare = scenario == "halogen_glare_bumpy_road"
    is_nir = sensor_tier == "tier2_nir_850nm"

    # Perspective road depth mapping: y -> approximate ground distance z_m
    road_progress = np.clip((yy - horizon_y) / max(1.0, height - horizon_y), 0.0, 1.0)
    z_ground = 10.0 / np.maximum(0.05, road_progress ** 1.15)  # ~10m at bottom, ~150m near horizon
    half_road_w = width * (0.045 + 0.44 * road_progress)
    in_road = (yy >= horizon_y) & (np.abs(xx - vanish_x) <= half_road_w)

    if is_day:
        img[:, :] = 152.0
        img[in_road] = 104.0 + 14.0 * road_progress[in_road]
    else:
        img[:, :] = 6.0
        # Physically realistic inverse-square own-headlight asphalt falloff
        # Dry asphalt reflectance is low (~0.10 vis, ~0.13 NIR)
        beam_lat = np.exp(-((xx - vanish_x) / np.maximum(14.0, half_road_w * 0.78)) ** 2)
        own_reach = 26.0 if not is_nir else 32.0
        falloff = np.minimum(1.0, (own_reach / np.maximum(10.0, z_ground)) ** 1.85)
        rain_atten = 0.65 if is_rain else 1.0
        asphalt_luma = 6.5 + (52.0 if not is_nir else 46.0) * beam_lat * falloff * rain_atten
        img[in_road] = asphalt_luma[in_road]

    # Oncoming headlight glare (opposite lane, left of road center in India RHD)
    glare_strength = 0.0
    if has_led_glare:
        glare_strength = 0.04 if is_nir else (0.94 if not is_rain else 0.90)
    elif has_halogen_glare:
        glare_strength = 0.46 if is_nir else 0.88

    hl_x = vanish_x - width * 0.14
    hl_y = horizon_y + height * 0.05
    if glare_strength > 0.01:
        dist_hl1 = np.hypot(xx - (hl_x - 6), yy - hl_y)
        dist_hl2 = np.hypot(xx - (hl_x + 6), yy - hl_y)
        core = 255.0 * glare_strength * (np.exp(-(dist_hl1 / 5.0) ** 2) + np.exp(-(dist_hl2 / 5.0) ** 2))
        veil_sigma = height * (0.28 if is_rain else 0.22)
        veil = 118.0 * glare_strength * np.exp(-((xx - hl_x) ** 2 + (yy - hl_y) ** 2) / (2.0 * veil_sigma ** 2))
        # Forward road reflection from oncoming headlights (illuminates road behind obstacle!)
        refl_x = np.exp(-((xx - (vanish_x + width * 0.02)) / (width * 0.16)) ** 2)
        refl_y = np.exp(-((yy - (horizon_y + height * 0.18)) / (height * 0.18)) ** 2)
        road_refl = (72.0 if not is_rain else 85.0) * glare_strength * refl_x * refl_y * in_road
        if not is_nir and glare_strength > 0.65:
            img *= 0.65  # Auto-exposure collapse under oncoming high-beam glare
        img = img + core + veil + road_refl

    # Ground-truth obstacle geometry at exact distance_m
    obj_h = max(5, int(round(920.0 / max(10.0, distance_m))))
    if scenario == "pitch_black_parked_tractor":
        obj_w = max(7, int(round(obj_h * 1.25)))
    elif scenario == "led_glare_backlit_cattle":
        obj_w = max(6, int(round(obj_h * 1.15)))
    else:
        obj_w = max(5, int(round(obj_h * 0.60)))

    # Place obstacle inside ego lane (slightly right of center, anchored on road depth)
    prog_obj = min(0.94, (10.0 / max(10.0, distance_m)) ** (1.0 / 1.15))
    y_bottom = int(round(horizon_y + (height - horizon_y) * prog_obj))
    y_top = max(int(horizon_y) - obj_h // 2, y_bottom - obj_h)
    cx = int(round(vanish_x + width * 0.055))
    x0 = max(0, cx - obj_w // 2)
    x1 = min(width - 1, cx + obj_w // 2)
    y0 = max(0, y_top)
    y1 = min(height - 1, y_bottom)

    # Material reflectance & illumination reaching obstacle
    if scenario == "pitch_black_black_clothes":
        # TRUE PHOTON LIMIT: Black cotton reflects only 3.5% visible light vs 58% of 850nm NIR!
        rho = 0.58 if is_nir else 0.035
    elif scenario == "led_glare_backlit_cattle":
        rho = 0.55 if is_nir else 0.045
    elif scenario == "pitch_black_parked_tractor":
        rho = 0.44 if is_nir else 0.22  # Dusty iron/wood + faint reflector edge
    elif scenario == "daytime_rural_village":
        rho = 0.25
    else:
        rho = 0.50 if is_nir else 0.08

    if is_day:
        obj_luma = 42.0
    else:
        # Focused 850nm IR spotlight throws cleanly to 65-75m; visible low-beam drops off fast past 40m
        ir_or_vis_reach = 52.0 if is_nir else 27.0
        own_illum = (240.0 if is_nir else 175.0) * min(1.0, (ir_or_vis_reach / max(12.0, distance_m)) ** 1.75)
        if is_rain:
            own_illum *= 0.56
        # Forward veiling glare sitting in front of obstacle (washes out raw visible contrast)
        veil_front = 0.0
        if glare_strength > 0.01:
            veil_front = 42.0 * glare_strength * math.exp(-((cx - hl_x) ** 2) / (2.0 * (width * 0.28) ** 2))
        obj_luma = 5.5 + own_illum * rho + veil_front

    if y1 > y0 and x1 > x0:
        img[y0:y1, x0:x1] = obj_luma

    # Heavy monsoon rain streaks + periodic windshield wiper sweep
    is_wiper_frame = False
    if is_rain:
        for _ in range(75):
            rx = int(rng.integers(0, width - 3))
            ry = int(rng.integers(0, height - 10))
            rlen = int(rng.integers(5, 12))
            bright = float(rng.uniform(20.0, 68.0)) * (1.0 + 0.55 * glare_strength)
            for k in range(rlen):
                px = min(width - 1, rx + k // 3)
                py = min(height - 1, ry + k)
                img[py, px] = min(255.0, img[py, px] + bright)
        if frame_idx % 14 == 7:
            is_wiper_frame = True
            blade_y = (height * 0.72) - 0.35 * (xx - width * 0.15)
            img[np.abs(yy - blade_y) < 5.5] = 6.0

    # Budget Android phone CMOS sensor shot noise
    noise_std = 2.0 if is_day else (3.8 if is_nir else (5.8 if not is_rain else 7.8))
    img = np.clip(img + rng.normal(0.0, noise_std, img.shape), 0.0, 255.0).astype(np.float32)

    gt = {
        "distance_m": round(distance_m, 1),
        "bbox": (x0, y0, max(1, x1 - x0), max(1, y1 - y0)),
        "is_wiper_frame": is_wiper_frame,
        "pitch_jitter_px": pitch_jitter,
        "glare_strength": round(glare_strength, 2),
    }
    return img, gt
