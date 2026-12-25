"""
NIVIS - Local Zero-Dependency Server & Offline Mobile PWA Host.

Run with a single command:
    python app.py

Opens on http://localhost:8000 (and binds 0.0.0.0:8000 so you can open it
directly on any Android phone over local Wi-Fi!).
"""

from __future__ import annotations
import json
import os
import sys
import math
import mimetypes
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT_DIR)

from engine.speed_physics import evaluate_speed_safety
from engine.sanjaya_audit import (
    build_sanjaya_geojson,
    build_session_provenance,
    DEMO_FALLBACK_COORDS,
    ODISHA_NIGHT_CORRIDORS,
)

LIVE_LOGGED_EVENTS: list[dict] = []


def _parse_optional_float(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _clean_text(value, default: str) -> str:
    if not isinstance(value, str):
        return default
    text = value.strip()
    return text if text else default


class NivisHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.join(ROOT_DIR, "static"), **kwargs)

    def _send_json(self, payload: dict | list, status: int = 200):
        raw = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, abs_path: str, download_name: str | None = None):
        if not os.path.isfile(abs_path):
            self.send_error(404, "File not found")
            return
        ctype, _ = mimetypes.guess_type(abs_path)
        ctype = ctype or "application/octet-stream"
        with open(abs_path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/benchmark":
            report_path = os.path.join(ROOT_DIR, "results", "benchmark_report.json")
            if not os.path.isfile(report_path):
                from benchmark_failures import run_benchmark
                os.chdir(ROOT_DIR)
                data = run_benchmark()
            else:
                with open(report_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            return self._send_json(data)

        if path == "/api/sanjaya/geojson":
            return self._send_json(build_sanjaya_geojson(LIVE_LOGGED_EVENTS))

        if path == "/api/sanjaya/download":
            payload = build_sanjaya_geojson(LIVE_LOGGED_EVENTS)
            raw = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/geo+json")
            self.send_header("Content-Disposition", 'attachment; filename="nivis_odisha_sanjaya.geojson"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if path == "/api/corridors":
            return self._send_json({"corridors": ODISHA_NIGHT_CORRIDORS + LIVE_LOGGED_EVENTS})

        if path == "/assets/benchmark_charts.png":
            return self._send_file(os.path.join(ROOT_DIR, "results", "benchmark_charts.png"))

        if path == "/assets/nir_pod_schematic.svg":
            return self._send_file(os.path.join(ROOT_DIR, "hardware", "nir_pod_schematic.svg"))

        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length > 0 else b"{}"
        try:
            data = json.loads(body.decode("utf-8"))
        except Exception:
            data = {}

        if parsed.path == "/api/physics":
            res = evaluate_speed_safety(
                speed_kmh=float(data["speed_kmh"]) if data.get("speed_kmh") is not None else None,
                glare_index=float(data.get("glare_index", 0.6)),
                road_contrast=float(data.get("road_contrast", 0.5)),
                vehicle_class=data.get("vehicle_class", "car"),
                weather=data.get("weather", "dry"),
                sensor_tier=data.get("sensor_tier", "tier1_phone_rgb"),
                lighting_regime=data.get("lighting_regime", "night_glare"),
                oncoming_lamp_type=data.get("oncoming_lamp_type", "white_led"),
                grade_fraction=float(data.get("grade_fraction", 0.0)),
                curve_radius_m=data.get("curve_radius_m"),
                posted_speed_limit_kmh=float(data["posted_speed_limit_kmh"]) if data.get("posted_speed_limit_kmh") is not None else None,
                camera_unassessable_reason=data.get("camera_unassessable_reason"),
                live_gps_mode=bool(data.get("live_gps_mode", False)),
                gps_age_s=float(data["gps_age_s"]) if data.get("gps_age_s") is not None else None,
                gps_accuracy_m=float(data["gps_accuracy_m"]) if data.get("gps_accuracy_m") is not None else None,
            )
            return self._send_json(res.to_dict())

        if parsed.path == "/api/sanjaya/log":
            raw_lat = _parse_optional_float(data.get("lat"))
            raw_lon = _parse_optional_float(data.get("lon"))
            has_valid_coords = (
                raw_lat is not None
                and raw_lon is not None
                and -90.0 <= raw_lat <= 90.0
                and -180.0 <= raw_lon <= 180.0
            )
            lat = round(raw_lat, 6) if has_valid_coords else DEMO_FALLBACK_COORDS[0]
            lon = round(raw_lon, 6) if has_valid_coords else DEMO_FALLBACK_COORDS[1]

            speed_val = _parse_optional_float(data.get("speed_kmh"))
            d_vis_val = _parse_optional_float(data.get("d_vis_m"))
            ohi_val = _parse_optional_float(data.get("ohi"))
            gps_acc_val = _parse_optional_float(data.get("gps_accuracy_m"))
            if gps_acc_val is not None and gps_acc_val < 0:
                gps_acc_val = None

            provenance = build_session_provenance(
                raw_input_mode=data.get("input_mode"),
                raw_coordinate_source=data.get("coordinate_source"),
                has_valid_coords=has_valid_coords,
                has_visibility=d_vis_val is not None,
            )
            if provenance["coordinate_source"] != "device_gps_unverified":
                gps_acc_val = None

            if ohi_val is None:
                severity = "UNKNOWN"
            elif ohi_val >= 1.8:
                severity = "CRITICAL"
            else:
                severity = "HIGH"

            default_district = (
                "Khurda, Odisha (Demo Fallback Coords)"
                if provenance["coordinate_source"] == "demo_fallback_khurda"
                else "Odisha Corridor (Session Log)"
            )
            event = {
                "id": f"LIVE-LOG-{len(LIVE_LOGGED_EVENTS) + 1:02d}",
                "name": _clean_text(data.get("name"), "Session Night-Glare Event"),
                "road_type": provenance["road_type"],
                "district": _clean_text(data.get("district"), default_district),
                "lat": lat,
                "lon": lon,
                "avg_night_speed_kmh": round(speed_val, 1) if speed_val is not None else None,
                "measured_d_vis_m": round(d_vis_val, 1) if d_vis_val is not None else None,
                "peak_ohi": round(ohi_val, 2) if ohi_val is not None else None,
                "glare_events_per_night": 1,
                "dominant_hazard": _clean_text(data.get("hazard"), "High OHI / glare session event (unverified)"),
                "recommended_fix": "Audit for anti-glare screen / retroreflective studs / night speed limit",
                "est_fix_cost_inr": 85000,
                "severity": severity,
                "record_type": provenance["record_type"],
                "is_seeded": provenance["is_seeded"],
                "input_mode": provenance["input_mode"],
                "coordinate_source": provenance["coordinate_source"],
                "visibility_basis": provenance["visibility_basis"],
                "gps_accuracy_m": round(gps_acc_val, 1) if gps_acc_val is not None else None,
                "data_source": provenance["data_source"],
            }
            LIVE_LOGGED_EVENTS.append(event)
            return self._send_json({"status": "logged", "event": event, "total_live_logs": len(LIVE_LOGGED_EVENTS)})

        self.send_error(404, "Endpoint not found")

    def log_message(self, format, *args):
        # Clean concise server logs
        pass


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = HTTPServer(("0.0.0.0", port), NivisHandler)
    print("=" * 72)
    print(f" NIVIS Offline Mobile PWA & Audit Server running!")
    print(f"   -> Open on this PC : http://localhost:{port}")
    print(f"   -> Open on Phone   : http://<your-local-wifi-ip>:{port}")
    print(f"   -> Press Ctrl+C to stop")
    print("=" * 72)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down NIVIS server.")
        server.server_close()


if __name__ == "__main__":
    main()
