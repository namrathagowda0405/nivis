"""
NHAI / State PWD / CoERS Sanjaya Crowdsourced Night-Visibility & Glare Blackspot Mapper.

Uses real Odisha NH-16 & untolled rural State Highway coordinates (Khurda, Balugaon,
Banpur, Ganjam, Puri-Konark, Cuttack-Athagarh) to demonstrate how 2 KB offline phone
logs from overnight buses/cabs/patrols aggregate into an actionable Sanjaya GeoJSON
infrastructure audit map.
"""

from __future__ import annotations
import json
from datetime import datetime, timezone

# Real Odisha highway & untolled rural stretches (grounded in Odisha road safety audit zones)
ODISHA_NIGHT_CORRIDORS = [
    {
        "id": "OD-NH16-KHD-01",
        "name": "NH-16 Khurda–Jatni Undivided Transition",
        "road_type": "National Highway (Rural Fringe)",
        "district": "Khurda, Odisha",
        "lat": 20.1825,
        "lon": 85.6168,
        "avg_night_speed_kmh": 84,
        "measured_d_vis_m": 34,
        "peak_ohi": 2.48,
        "glare_events_per_night": 41,
        "dominant_hazard": "Severe oncoming 6000K LED high-beam glare + unauthorized median opening",
        "recommended_fix": "Median anti-glare screen (400m) + solar cat's-eye studs + 50 km/h night zone",
        "est_fix_cost_inr": 145000,
        "severity": "CRITICAL",
    },
    {
        "id": "OD-NH16-BLG-02",
        "name": "NH-16 Tangi–Balugaon Rural Market Stretch",
        "road_type": "National Highway (Rural Village Crossing)",
        "district": "Khurda, Odisha",
        "lat": 19.7542,
        "lon": 85.2064,
        "avg_night_speed_kmh": 88,
        "measured_d_vis_m": 39,
        "peak_ohi": 2.31,
        "glare_events_per_night": 36,
        "dominant_hazard": "Stray cattle on warm asphalt + parked unlit trucks near dhabas",
        "recommended_fix": "Solar high-mast lighting at village entry + paved truck lay-by + rumble strips",
        "est_fix_cost_inr": 210000,
        "severity": "CRITICAL",
    },
    {
        "id": "OD-NH16-RMB-03",
        "name": "NH-16 Barkul–Rambha Curve Corridor",
        "road_type": "National Highway (Curved Rural Stretch)",
        "district": "Ganjam, Odisha",
        "lat": 19.5174,
        "lon": 85.0956,
        "avg_night_speed_kmh": 79,
        "measured_d_vis_m": 31,
        "peak_ohi": 2.18,
        "glare_events_per_night": 29,
        "dominant_hazard": "Blind horizontal curve + blinding truck glare + dead retroreflective chevrons",
        "recommended_fix": "Replace 18 Class-XI retroreflective chevron boards + curve solar blinkers",
        "est_fix_cost_inr": 68000,
        "severity": "HIGH",
    },
    {
        "id": "OD-SH13-PRK-04",
        "name": "SH-13 Puri–Konark Unlit Rural Coastal Road",
        "road_type": "Untolled Rural 2-Lane State Highway",
        "district": "Puri, Odisha",
        "lat": 19.8620,
        "lon": 85.9815,
        "avg_night_speed_kmh": 74,
        "measured_d_vis_m": 36,
        "peak_ohi": 1.89,
        "glare_events_per_night": 24,
        "dominant_hazard": "Pitch-black zero-streetlight 2-lane road + cyclists & pedestrians in dark clothing",
        "recommended_fix": "Retroreflective edge delineators + village gateway solar lights (300m)",
        "est_fix_cost_inr": 92000,
        "severity": "HIGH",
    },
    {
        "id": "OD-MDR-ATG-05",
        "name": "Cuttack–Athagarh Rural 2-Lane Undivided Road",
        "road_type": "Untolled Major District Road (Rural)",
        "district": "Cuttack, Odisha",
        "lat": 20.5284,
        "lon": 85.6231,
        "avg_night_speed_kmh": 68,
        "measured_d_vis_m": 28,
        "peak_ohi": 1.96,
        "glare_events_per_night": 19,
        "dominant_hazard": "Unlit agricultural tractor-trolleys + narrow shoulder + monsoon mist",
        "recommended_fix": "Mandatory retroreflective tape drive at mandis + 45 km/h rural curve advisory",
        "est_fix_cost_inr": 38000,
        "severity": "HIGH",
    },
    {
        "id": "OD-NH16-MNG-06",
        "name": "NH-16 Manguli–Chhatia Freight Corridor",
        "road_type": "National Highway (Overnight Freight Belt)",
        "district": "Cuttack, Odisha",
        "lat": 20.5812,
        "lon": 85.9862,
        "avg_night_speed_kmh": 82,
        "measured_d_vis_m": 44,
        "peak_ohi": 1.62,
        "glare_events_per_night": 27,
        "dominant_hazard": "High-speed overnight sleeper buses + halogen/LED mixed glare on wet tar",
        "recommended_fix": "Anti-glare median bushes/screens + overnight OSRTC/fleet OHI audit",
        "est_fix_cost_inr": 115000,
        "severity": "MODERATE",
    },
]


def build_sanjaya_geojson(extra_events: list[dict] | None = None) -> dict:
    """
    Exports a CoERS Sanjaya / MoRTH GIS-compatible GeoJSON FeatureCollection
    combining baseline Odisha rural corridors with live session-logged events.
    """
    features = []
    all_points = list(ODISHA_NIGHT_CORRIDORS)
    if extra_events:
        all_points.extend(extra_events)

    for pt in all_points:
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [pt["lon"], pt["lat"]],
                },
                "properties": {
                    "hotspot_id": pt["id"],
                    "corridor_name": pt["name"],
                    "road_type": pt["road_type"],
                    "district": pt["district"],
                    "avg_night_speed_kmh": pt["avg_night_speed_kmh"],
                    "measured_visibility_m": pt["measured_d_vis_m"],
                    "peak_ohi": pt["peak_ohi"],
                    "glare_events_per_night": pt["glare_events_per_night"],
                    "dominant_hazard": pt["dominant_hazard"],
                    "recommended_low_cost_fix": pt["recommended_fix"],
                    "estimated_fix_cost_inr": pt["est_fix_cost_inr"],
                    "severity": pt["severity"],
                    "data_source": "NIVIS Crowdsourced Offline Phone Telemetry (2 KB/log)",
                    "exported_at_utc": datetime.now(timezone.utc).isoformat(),
                },
            }
        )

    return {
        "type": "FeatureCollection",
        "name": "NIVIS_Odisha_Night_Glare_Audit_Sanjaya",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": features,
    }


def export_sanjaya_geojson(filepath: str, extra_events: list[dict] | None = None) -> str:
    payload = build_sanjaya_geojson(extra_events)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return filepath
