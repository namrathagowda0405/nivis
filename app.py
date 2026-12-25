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
from collections import OrderedDict
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT_DIR)

from engine.speed_physics import evaluate_speed_safety, VEHICLE_PROFILES, WEATHER_FRICTION
from engine.sanjaya_audit import (
    build_sanjaya_geojson,
    build_session_provenance,
    DEMO_FALLBACK_COORDS,
    is_exact_fallback_coords,
    ODISHA_NIGHT_CORRIDORS,
    PUBLIC_COORD_DECIMALS,
)

MAX_BODY_BYTES = 65536
MAX_DRAIN_BYTES = 131072
MAX_IDEMPOTENCY_KEY_LEN = 128
MAX_LIVE_EVENTS = 500
REQUEST_TIMEOUT_S = 5.0

# Ephemeral in-memory storage (bounded to the newest MAX_LIVE_EVENTS records).
# Deduplication is only guaranteed while an event remains retained and before process restart.
LIVE_LOGGED_EVENTS: list[dict] = []
LOG_IDEMPOTENCY_INDEX: OrderedDict[str, dict] = OrderedDict()
EVENT_ID_TO_IDEM_KEY: dict[str, str] = {}
LIVE_EVENT_SEQ: int = 0


def _record_live_event(event: dict, idempotency_key: str | None) -> None:
    while len(LIVE_LOGGED_EVENTS) >= MAX_LIVE_EVENTS:
        evicted = LIVE_LOGGED_EVENTS.pop(0)
        evicted_key = EVENT_ID_TO_IDEM_KEY.pop(evicted["id"], None)
        if evicted_key is not None:
            LOG_IDEMPOTENCY_INDEX.pop(evicted_key, None)
    LIVE_LOGGED_EVENTS.append(event)
    if idempotency_key is not None:
        LOG_IDEMPOTENCY_INDEX[idempotency_key] = event
        LOG_IDEMPOTENCY_INDEX.move_to_end(idempotency_key)
        EVENT_ID_TO_IDEM_KEY[event["id"]] = idempotency_key


def _parse_optional_float(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return num if math.isfinite(num) else None


def _clean_text(value, default: str) -> str:
    if not isinstance(value, str):
        return default
    text = value.strip()
    return text if text else default


class NivisHandler(SimpleHTTPRequestHandler):
    timeout = REQUEST_TIMEOUT_S

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.join(ROOT_DIR, "static"), **kwargs)

    def _send_json(self, payload: dict | list, status: int = 200):
        raw = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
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
        global LIVE_EVENT_SEQ
        parsed = urlparse(self.path)

        if self.headers.get("Transfer-Encoding") is not None:
            self.close_connection = True
            return self._send_json({"error": "Transfer-Encoding is not supported"}, status=501)

        cl_headers = self.headers.get_all("Content-Length") or []
        if len(cl_headers) > 1:
            self.close_connection = True
            return self._send_json({"error": "Duplicate Content-Length headers"}, status=400)
        if len(cl_headers) == 0:
            length = 0
        else:
            raw_len = cl_headers[0].strip()
            if not raw_len or not raw_len.isascii() or not raw_len.isdigit():
                self.close_connection = True
                return self._send_json({"error": "Invalid Content-Length header"}, status=400)
            length = int(raw_len)

        if length > MAX_BODY_BYTES:
            self.close_connection = True
            try:
                remaining = min(length, MAX_DRAIN_BYTES)
                while remaining > 0:
                    chunk = self.rfile.read(min(remaining, 16384))
                    if not chunk:
                        break
                    remaining -= len(chunk)
            except (TimeoutError, OSError):
                pass
            return self._send_json({"error": f"Request body too large (max {MAX_BODY_BYTES} bytes)"}, status=413)

        try:
            body = self.rfile.read(length) if length > 0 else b"{}"
        except (TimeoutError, OSError):
            self.close_connection = True
            return self._send_json({"error": "Request body read timed out"}, status=408)

        if len(body) != length:
            self.close_connection = True
            return self._send_json({"error": "Incomplete request body"}, status=400)

        try:
            data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            return self._send_json({"error": "Invalid JSON body"}, status=400)
        if not isinstance(data, dict):
            return self._send_json({"error": "JSON body must be an object"}, status=400)

        if parsed.path == "/api/physics":
            def _num_or_default(key: str, default: float | None):
                val = data.get(key)
                if val is None:
                    return default, True
                parsed_num = _parse_optional_float(val)
                return parsed_num, parsed_num is not None

            def _str_or_default(key: str, default: str | None, allowed: set[str] | None = None):
                if key not in data or data[key] is None:
                    return default, True
                val = data[key]
                if not isinstance(val, str):
                    return None, False
                if allowed is not None and val not in allowed:
                    return None, False
                return val, True

            speed_kmh, ok_s = _num_or_default("speed_kmh", None)
            glare_index, ok_g = _num_or_default("glare_index", 0.6)
            road_contrast, ok_rc = _num_or_default("road_contrast", 0.5)
            grade_fraction, ok_gr = _num_or_default("grade_fraction", 0.0)
            curve_radius_m, ok_cr = _num_or_default("curve_radius_m", None)
            posted_limit, ok_pl = _num_or_default("posted_speed_limit_kmh", None)
            gps_age_s, ok_ga = _num_or_default("gps_age_s", None)
            gps_accuracy_m, ok_acc = _num_or_default("gps_accuracy_m", None)
            if not all((ok_s, ok_g, ok_rc, ok_gr, ok_cr, ok_pl, ok_ga, ok_acc)):
                return self._send_json({"error": "Invalid numeric parameter in /api/physics request"}, status=400)

            vehicle_class, ok_vc = _str_or_default("vehicle_class", "car", set(VEHICLE_PROFILES.keys()))
            weather, ok_w = _str_or_default("weather", "dry", set(WEATHER_FRICTION.keys()))
            sensor_tier, ok_st = _str_or_default("sensor_tier", "tier1_phone_rgb")
            lighting_regime, ok_lr = _str_or_default("lighting_regime", "night_glare")
            oncoming_lamp_type, ok_lt = _str_or_default("oncoming_lamp_type", "white_led")
            camera_unass_reason, ok_ur = _str_or_default("camera_unassessable_reason", None)
            if not all((ok_vc, ok_w, ok_st, ok_lr, ok_lt, ok_ur)):
                return self._send_json({"error": "Invalid string/enum parameter in /api/physics request"}, status=400)

            res = evaluate_speed_safety(
                speed_kmh=speed_kmh,
                glare_index=glare_index,
                road_contrast=road_contrast,
                vehicle_class=vehicle_class,
                weather=weather,
                sensor_tier=sensor_tier,
                lighting_regime=lighting_regime,
                oncoming_lamp_type=oncoming_lamp_type,
                grade_fraction=grade_fraction,
                curve_radius_m=curve_radius_m,
                posted_speed_limit_kmh=posted_limit,
                camera_unassessable_reason=camera_unass_reason,
                live_gps_mode=bool(data.get("live_gps_mode", False)),
                gps_age_s=gps_age_s,
                gps_accuracy_m=gps_accuracy_m,
            )
            return self._send_json(res.to_dict())

        if parsed.path == "/api/sanjaya/log":
            raw_key = data.get("idempotency_key")
            idempotency_key = None
            if raw_key is not None:
                if not isinstance(raw_key, str):
                    return self._send_json({"error": "idempotency_key must be a string"}, status=400)
                cleaned_key = raw_key.strip()
                if cleaned_key:
                    if len(cleaned_key) > MAX_IDEMPOTENCY_KEY_LEN:
                        return self._send_json({"error": "idempotency_key too long"}, status=400)
                    idempotency_key = cleaned_key
                    if idempotency_key in LOG_IDEMPOTENCY_INDEX:
                        return self._send_json({
                            "status": "duplicate",
                            "duplicate": True,
                            "event": LOG_IDEMPOTENCY_INDEX[idempotency_key],
                            "total_live_logs": len(LIVE_LOGGED_EVENTS),
                        })

            raw_lat = _parse_optional_float(data.get("lat"))
            raw_lon = _parse_optional_float(data.get("lon"))
            has_valid_coords = (
                raw_lat is not None
                and raw_lon is not None
                and -90.0 <= raw_lat <= 90.0
                and -180.0 <= raw_lon <= 180.0
            )
            raw_mode = data.get("input_mode")
            raw_coord_src = data.get("coordinate_source")
            raw_gps_consent = data.get("gps_consent")
            gps_consent_granted = raw_gps_consent is True
            fallback_match = is_exact_fallback_coords(raw_lat, raw_lon) if has_valid_coords else False

            # Authoritative server-side GPS consent gate:
            # Non-fallback coordinates are rejected (HTTP 400, never misclassified as demo fallback) when:
            #   - gps_consent is explicitly False (or non-bool when claiming device GPS)
            #   - input_mode is "camera" without explicit gps_consent=True
            #   - coordinate_source claims device_gps / device_gps_unverified without explicit gps_consent=True
            if has_valid_coords and not fallback_match:
                is_device_claim = raw_coord_src in ("device_gps_unverified", "device_gps")
                is_camera_mode = raw_mode == "camera"
                explicit_refusal = raw_gps_consent is False
                if explicit_refusal or ((is_device_claim or is_camera_mode) and not gps_consent_granted):
                    return self._send_json(
                        {"error": "Explicit gps_consent=true is required to store non-fallback device coordinates"},
                        status=400,
                    )

            speed_val = _parse_optional_float(data.get("speed_kmh"))
            d_vis_val = _parse_optional_float(data.get("d_vis_m"))
            ohi_val = _parse_optional_float(data.get("ohi"))
            gps_acc_val = _parse_optional_float(data.get("gps_accuracy_m"))
            if gps_acc_val is not None and gps_acc_val < 0:
                gps_acc_val = None

            provenance = build_session_provenance(
                raw_input_mode=raw_mode,
                raw_coordinate_source=raw_coord_src,
                has_valid_coords=has_valid_coords,
                has_visibility=d_vis_val is not None,
                is_exact_fallback_coords=fallback_match,
            )
            if provenance["coordinate_source"] != "device_gps_unverified":
                gps_acc_val = None

            if not has_valid_coords or provenance["coordinate_source"] == "demo_fallback_khurda":
                lat = DEMO_FALLBACK_COORDS[0]
                lon = DEMO_FALLBACK_COORDS[1]
                coord_precision = "demo_fallback"
            else:
                # Coarsen shared coordinates to 3 decimals (~110 m grid; minimum precision reduction, not anonymity)
                lat = round(raw_lat, PUBLIC_COORD_DECIMALS)
                lon = round(raw_lon, PUBLIC_COORD_DECIMALS)
                coord_precision = "coarsened_3dp_min_reduction"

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
            LIVE_EVENT_SEQ += 1
            event = {
                "id": f"LIVE-LOG-{LIVE_EVENT_SEQ:02d}",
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
                "coordinate_precision": coord_precision,
                "visibility_basis": provenance["visibility_basis"],
                "gps_accuracy_m": round(gps_acc_val, 1) if gps_acc_val is not None else None,
                "data_source": provenance["data_source"],
            }
            _record_live_event(event, idempotency_key)
            return self._send_json({"status": "logged", "duplicate": False, "event": event, "total_live_logs": len(LIVE_LOGGED_EVENTS)})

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
