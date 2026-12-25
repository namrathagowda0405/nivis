"""
IRC:73 / IRC:SP:84 Braking Physics & Holladay-Stiles Visibility-Bounded Speed Engine.

Computes:
  1. Stopping Sight Distance d_stop(v, mu, grade, vehicle_class)
  2. Live Effective Visible Distance D_vis(glare_index, ambient_lux, rain_level, mode)
  3. Overdriving-Your-Headlights Index: OHI = d_stop / D_vis
  4. Exact Safe Speed Ceiling V_safe (km/h) such that d_stop(V_safe) <= D_vis
"""

from __future__ import annotations
import math
from dataclasses import dataclass, asdict
from typing import Literal

VehicleClass = Literal["car", "heavy_truck_bus", "two_wheeler"]
WeatherMode = Literal["dry", "light_rain", "heavy_rain", "dense_fog"]
SensorTier = Literal["tier1_phone_rgb", "tier2_nir_850nm"]

GRAVITY = 9.81

# IRC:73 / IRC:SP:84 conservative longitudinal friction & reaction parameters
# Heavy commercial vehicles in India have longer pneumatic brake-lag + lower deceleration.
VEHICLE_PROFILES = {
    "car": {
        "label": "Passenger Car / Cab",
        "reaction_time_s": 2.0,     # Night/unexpected rural hazard perception-reaction (IRC uses 2.5s design, 2.0s active alert)
        "brake_efficiency": 1.00,
        "low_beam_reach_m": 58.0,
        "eye_height_m": 1.20,
    },
    "heavy_truck_bus": {
        "label": "Heavy Truck / Overnight Bus",
        "reaction_time_s": 2.4,     # Includes air-brake actuation lag (~0.4s)
        "brake_efficiency": 0.76,   # Loaded Indian HCV deceleration factor
        "low_beam_reach_m": 65.0,   # Higher mounting point, slightly longer throw
        "eye_height_m": 2.10,
    },
    "two_wheeler": {
        "label": "Two-Wheeler",
        "reaction_time_s": 1.8,
        "brake_efficiency": 0.85,   # Conservative to prevent front-wheel lockup on rural gravel/wet tar
        "low_beam_reach_m": 42.0,
        "eye_height_m": 1.35,
    },
}

# Pavement friction coefficients (IRC:73 wet/dry rural bituminous asphalt)
WEATHER_FRICTION = {
    "dry": 0.36,
    "light_rain": 0.27,
    "heavy_rain": 0.22,   # ~45% longer braking distance than dry
    "dense_fog": 0.28,    # Damp/dew-slick winter asphalt
}

# Atmospheric visibility attenuation factor on effective visible range
WEATHER_VIS_ATTEN = {
    "dry": 1.00,
    "light_rain": 0.80,
    "heavy_rain": 0.52,
    "dense_fog": 0.38,
}


@dataclass
class SpeedSafetyState:
    speed_kmh: float
    vehicle_class: str
    weather: str
    sensor_tier: str
    glare_index: float             # 0.0 (no glare) -> 1.0 (severe blinding glare)
    veiling_luminance_cd_m2: float # Holladay-Stiles proxy
    effective_visibility_m: float  # Live D_vis (m)
    stopping_distance_m: float     # Live d_stop (m)
    ohi: float                     # Overdriving-Your-Headlights Index (d_stop / D_vis)
    safe_speed_kmh: float          # Exact V_safe where OHI == 1.0
    blind_gap_m: float             # max(0, d_stop - D_vis)
    risk_level: str                # SAFE | CAUTION | BLIND_OVERSPEED | GLARE_BLACKOUT
    vision_status: str             # NOMINAL | ASSISTED_GLARE | DEGRADED_BLACKOUT
    advisory_message: str

    def to_dict(self) -> dict:
        return asdict(self)


def compute_stopping_distance_m(
    speed_kmh: float,
    vehicle_class: VehicleClass = "car",
    weather: WeatherMode = "dry",
    grade_fraction: float = 0.0,
) -> float:
    """
    IRC stopping distance equation:
      d_stop = v * t_r + v^2 / (2 * g * (mu_eff + grade))
    grade_fraction: negative for downhill (e.g. -0.04 for 4% downhill).
    """
    v_ms = max(0.0, speed_kmh) / 3.6
    profile = VEHICLE_PROFILES.get(vehicle_class, VEHICLE_PROFILES["car"])
    mu_base = WEATHER_FRICTION.get(weather, 0.36)
    mu_eff = max(0.12, mu_base * profile["brake_efficiency"] + grade_fraction)
    t_r = profile["reaction_time_s"]
    return v_ms * t_r + (v_ms * v_ms) / (2.0 * GRAVITY * mu_eff)


def compute_safe_speed_kmh(
    visible_distance_m: float,
    vehicle_class: VehicleClass = "car",
    weather: WeatherMode = "dry",
    grade_fraction: float = 0.0,
    curve_radius_m: float | None = None,
) -> float:
    """
    Analytically solves d_stop(v) = D_vis for v >= 0:
      (1 / (2*a)) * v^2 + t_r * v - D_vis = 0
    Also caps by IRC:73 horizontal curve safe speed if curve_radius_m is given.
    """
    profile = VEHICLE_PROFILES.get(vehicle_class, VEHICLE_PROFILES["car"])
    mu_base = WEATHER_FRICTION.get(weather, 0.36)
    mu_eff = max(0.12, mu_base * profile["brake_efficiency"] + grade_fraction)
    a = GRAVITY * mu_eff
    t_r = profile["reaction_time_s"]
    d = max(5.0, visible_distance_m)

    # Quadratic root: v = a * (-t_r + sqrt(t_r^2 + 2*d/a))
    v_ms = a * (-t_r + math.sqrt(t_r * t_r + (2.0 * d) / a))
    v_kmh = max(15.0, v_ms * 3.6)

    if curve_radius_m is not None and curve_radius_m > 10.0:
        # IRC:73 curve formula: e + f = V^2 / (127 * R), conservative e=0.05, f=0.15 (dry) or 0.11 (wet)
        f_lat = 0.15 if weather == "dry" else 0.11
        v_curve_kmh = math.sqrt(127.0 * curve_radius_m * (0.05 + f_lat))
        v_kmh = min(v_kmh, v_curve_kmh)

    return round(min(v_kmh, 100.0), 1)


def compute_effective_visibility_m(
    glare_index: float,
    road_contrast: float,
    vehicle_class: VehicleClass = "car",
    weather: WeatherMode = "dry",
    sensor_tier: SensorTier = "tier1_phone_rgb",
    lighting_regime: str = "night_glare",
    oncoming_lamp_type: str = "white_led",
) -> tuple[float, float, str]:
    """
    Computes live effective visible distance D_vis (meters) and Holladay-Stiles
    veiling luminance proxy (cd/m^2).

    Physics grounded:
    - Tier 1 (Bare visible phone): White LED & Halogen glare both collapse contrast
      via veiling luminance L_v = k * E_glare / theta^2.
    - Tier 2 (850 nm NIR Bandpass + 12V IR Pod):
      * White LEDs emit <3% energy at 850 nm -> >92% glare immunity.
      * Older Halogen bulbs emit ~42% relative IR -> partial glare still occurs!
      * Heavy rain / dense fog still scatter 850 nm light.
    """
    profile = VEHICLE_PROFILES.get(vehicle_class, VEHICLE_PROFILES["car"])
    base_reach = profile["low_beam_reach_m"]
    weather_factor = WEATHER_VIS_ATTEN.get(weather, 1.0)

    if lighting_regime == "daytime":
        d_vis = 140.0 * weather_factor
        return round(d_vis, 1), 0.5, "NOMINAL"

    g = max(0.0, min(1.0, glare_index))

    if sensor_tier == "tier2_nir_850nm":
        # 850 nm focused IR spotlight reaches ~66m dry for dark cloth/cattle
        nir_reach = max(base_reach, 66.0)
        if oncoming_lamp_type == "white_led":
            # White LED (GaN+YAG) has negligible 850nm tail (<3%)
            effective_glare = g * 0.06
        elif oncoming_lamp_type == "halogen":
            # Older tungsten halogen emits ~46% relative 850nm IR
            effective_glare = g * 0.48
        else:
            effective_glare = g * 0.05
        nir_weather = min(1.0, weather_factor * 1.06)
        d_vis = nir_reach * nir_weather * (1.0 - 0.56 * effective_glare)
    else:
        # Tier 1: Bare budget phone visible-light sensor
        # Veiling glare collapses visible range sharply (from ~58m down to ~20-26m)
        effective_glare = g
        d_vis = base_reach * weather_factor * (1.0 - 0.64 * effective_glare)

    d_vis = max(14.0, min(140.0, d_vis))
    # Holladay-Stiles veiling luminance proxy (cd/m^2) for a 2.5 deg off-axis rural oncoming beam
    veiling_lv = round(10.0 * (effective_glare ** 1.6) * 4.5, 2)

    if d_vis < 24.0 or effective_glare > 0.78:
        vision_status = "DEGRADED_BLACKOUT"
    elif effective_glare > 0.30:
        vision_status = "ASSISTED_GLARE"
    else:
        vision_status = "NOMINAL"

    return round(d_vis, 1), veiling_lv, vision_status


def evaluate_speed_safety(
    speed_kmh: float,
    glare_index: float,
    road_contrast: float,
    vehicle_class: VehicleClass = "car",
    weather: WeatherMode = "dry",
    sensor_tier: SensorTier = "tier1_phone_rgb",
    lighting_regime: str = "night_glare",
    oncoming_lamp_type: str = "white_led",
    grade_fraction: float = 0.0,
    curve_radius_m: float | None = None,
) -> SpeedSafetyState:
    d_vis, lv, vision_status = compute_effective_visibility_m(
        glare_index=glare_index,
        road_contrast=road_contrast,
        vehicle_class=vehicle_class,
        weather=weather,
        sensor_tier=sensor_tier,
        lighting_regime=lighting_regime,
        oncoming_lamp_type=oncoming_lamp_type,
    )
    d_stop = compute_stopping_distance_m(speed_kmh, vehicle_class, weather, grade_fraction)
    v_safe = compute_safe_speed_kmh(d_vis, vehicle_class, weather, grade_fraction, curve_radius_m)
    ohi = round(d_stop / max(1.0, d_vis), 2)
    blind_gap = round(max(0.0, d_stop - d_vis), 1)

    if vision_status == "DEGRADED_BLACKOUT" and ohi > 1.0:
        risk_level = "GLARE_BLACKOUT"
        msg = f"Vision blocked ({d_vis:.0f}m) — slow below {v_safe:.0f} km/h now!"
    elif ohi > 1.25:
        risk_level = "BLIND_OVERSPEED"
        msg = f"Outdriving visibility by {blind_gap:.0f}m — drop to {v_safe:.0f} km/h"
    elif ohi > 1.0:
        risk_level = "CAUTION"
        msg = f"Tight stopping margin — ease to {v_safe:.0f} km/h"
    else:
        risk_level = "SAFE"
        msg = f"Stopping distance ({d_stop:.0f}m) within visible range ({d_vis:.0f}m)"

    return SpeedSafetyState(
        speed_kmh=round(speed_kmh, 1),
        vehicle_class=vehicle_class,
        weather=weather,
        sensor_tier=sensor_tier,
        glare_index=round(glare_index, 3),
        veiling_luminance_cd_m2=lv,
        effective_visibility_m=d_vis,
        stopping_distance_m=round(d_stop, 1),
        ohi=ohi,
        safe_speed_kmh=v_safe,
        blind_gap_m=blind_gap,
        risk_level=risk_level,
        vision_status=vision_status,
        advisory_message=msg,
    )
