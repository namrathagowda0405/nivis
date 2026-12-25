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
import socket
import mimetypes
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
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
MAX_CONTENT_LENGTH_DIGITS = 10
MAX_IDEMPOTENCY_KEY_LEN = 128
MAX_LIVE_EVENTS = 500
MAX_REVOKED_KEYS = 1000
REQUEST_TIMEOUT_S = 5.0
MAX_CONCURRENT_WORKERS = 16
MAX_PENDING_CONNECTIONS = 32

ALLOWED_SENSOR_TIERS = {"tier1_phone_rgb", "tier2_nir_850nm"}
ALLOWED_LIGHTING_REGIMES = {"night_glare", "night_dark", "daytime"}
ALLOWED_ONCOMING_LAMP_TYPES = {"white_led", "halogen", "none"}

# Ephemeral in-memory storage (bounded to the newest MAX_LIVE_EVENTS records).
# Synchronized with STATE_LOCK; network I/O is never performed while holding STATE_LOCK.
STATE_LOCK = threading.Lock()
BENCHMARK_LOCK = threading.Lock()
LIVE_LOGGED_EVENTS: list[dict] = []
LOG_IDEMPOTENCY_INDEX: OrderedDict[str, dict] = OrderedDict()
EVENT_ID_TO_IDEM_KEY: dict[str, str] = {}
REVOKED_IDEMPOTENCY_KEYS: OrderedDict[str, None] = OrderedDict()
LIVE_EVENT_SEQ: int = 0


def _discover_local_hosts() -> set[str]:
    hosts = {"localhost", "127.0.0.1", "[::1]", "::1"}
    try:
        hostname = socket.gethostname()
        if hostname:
            hosts.add(hostname.lower())
            for info in socket.getaddrinfo(hostname, None):
                ip = info[4][0]
                if ":" in ip:
                    hosts.add(f"[{ip.lower()}]")
                else:
                    hosts.add(ip.lower())
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            local_ip = s.getsockname()[0]
            if local_ip:
                hosts.add(local_ip.lower())
    except OSError:
        pass
    return hosts


def build_allowed_host_authorities(port: int) -> set[str]:
    """
    Explicit allowlist of valid Host authorities (defends against DNS rebinding).
    Operators deploying behind a reverse proxy can add hosts via NIVIS_ALLOWED_HOSTS
    (comma-separated, e.g. 'nivis.example.com,nivis.example.com:443').
    """
    allowed: set[str] = set()
    for h in _discover_local_hosts():
        allowed.add(h)
        if not (h.startswith("[") and "]:" in h) and (":" not in h or h.startswith("[")):
            allowed.add(f"{h}:{port}")
    extra = os.environ.get("NIVIS_ALLOWED_HOSTS", "")
    for item in extra.split(","):
        cleaned = item.strip().lower()
        if cleaned:
            allowed.add(cleaned)
    return allowed


def _record_live_event_locked(event: dict, idempotency_key: str) -> None:
    while len(LIVE_LOGGED_EVENTS) >= MAX_LIVE_EVENTS:
        evicted = LIVE_LOGGED_EVENTS.pop(0)
        evicted_key = EVENT_ID_TO_IDEM_KEY.pop(evicted["id"], None)
        if evicted_key is not None:
            LOG_IDEMPOTENCY_INDEX.pop(evicted_key, None)
    LIVE_LOGGED_EVENTS.append(event)
    LOG_IDEMPOTENCY_INDEX[idempotency_key] = event
    LOG_IDEMPOTENCY_INDEX.move_to_end(idempotency_key)
    EVENT_ID_TO_IDEM_KEY[event["id"]] = idempotency_key


def _revoke_live_event_locked(idempotency_key: str) -> bool:
    """Tombstone idempotency_key and purge any already-stored event matching it."""
    while len(REVOKED_IDEMPOTENCY_KEYS) >= MAX_REVOKED_KEYS:
        REVOKED_IDEMPOTENCY_KEYS.popitem(last=False)
    REVOKED_IDEMPOTENCY_KEYS[idempotency_key] = None
    REVOKED_IDEMPOTENCY_KEYS.move_to_end(idempotency_key)

    existing = LOG_IDEMPOTENCY_INDEX.pop(idempotency_key, None)
    if existing is None:
        return False
    ev_id = existing.get("id")
    if ev_id is not None:
        EVENT_ID_TO_IDEM_KEY.pop(ev_id, None)
    for idx, ev in enumerate(LIVE_LOGGED_EVENTS):
        if ev.get("id") == ev_id:
            LIVE_LOGGED_EVENTS.pop(idx)
            break
    return True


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


class _DeadlineReader:
    """Wraps socket rfile to enforce a total wall-clock deadline across request-line, headers, body, and draining."""

    def __init__(self, raw_rfile, sock, deadline: float):
        self._raw = raw_rfile
        self._sock = sock
        self._deadline = deadline
        self._buf = bytearray()

    def set_deadline(self, deadline: float) -> None:
        self._deadline = deadline

    def _fill(self, max_bytes: int = 4096) -> int:
        rem = self._deadline - time.monotonic()
        if rem <= 0:
            raise TimeoutError("Request deadline exceeded")
        self._sock.settimeout(rem)
        chunk = self._raw.read1(max_bytes)
        if chunk:
            self._buf.extend(chunk)
        return len(chunk)

    def readline(self, limit: int = -1) -> bytes:
        while True:
            nl = self._buf.find(b"\n")
            if nl != -1:
                end = nl + 1
                if limit >= 0 and end > limit:
                    end = limit
                out = bytes(self._buf[:end])
                del self._buf[:end]
                return out
            if limit >= 0 and len(self._buf) >= limit:
                out = bytes(self._buf[:limit])
                del self._buf[:limit]
                return out
            if self._fill() == 0:
                out = bytes(self._buf)
                self._buf.clear()
                return out

    def read1(self, limit: int = 4096) -> bytes:
        if self._buf:
            n = len(self._buf) if limit < 0 else min(len(self._buf), limit)
            out = bytes(self._buf[:n])
            del self._buf[:n]
            return out
        rem = self._deadline - time.monotonic()
        if rem <= 0:
            raise TimeoutError("Request deadline exceeded")
        self._sock.settimeout(rem)
        return self._raw.read1(4096 if limit < 0 else limit)

    def read(self, limit: int = -1) -> bytes:
        out = bytearray()
        while limit < 0 or len(out) < limit:
            want = 4096 if limit < 0 else min(limit - len(out), 4096)
            chunk = self.read1(want)
            if not chunk:
                break
            out.extend(chunk)
        return bytes(out)

    def close(self) -> None:
        self._raw.close()


class BoundedThreadingHTTPServer(HTTPServer):
    """
    Bounded worker-pool HTTP server preventing thread-exhaustion DoS under
    concurrent slow or heavy clients. Rejects excess admissions with HTTP 503.
    """

    allow_reuse_address = True

    def __init__(
        self,
        server_address,
        RequestHandlerClass,
        max_workers: int = MAX_CONCURRENT_WORKERS,
        max_pending: int = MAX_PENDING_CONNECTIONS,
        allowed_hosts: set[str] | None = None,
    ):
        self._max_workers = max(1, int(max_workers))
        self._max_pending = max(0, int(max_pending))
        self._admission_sem = threading.BoundedSemaphore(self._max_workers + self._max_pending)
        self._executor = ThreadPoolExecutor(max_workers=self._max_workers, thread_name_prefix="nivis-http")
        super().__init__(server_address, RequestHandlerClass)
        bound_port = self.server_address[1]
        self.allowed_hosts = allowed_hosts if allowed_hosts is not None else build_allowed_host_authorities(bound_port)

    def _run_request(self, request, client_address):
        try:
            self.finish_request(request, client_address)
        except Exception:
            self.handle_error(request, client_address)
        finally:
            self.shutdown_request(request)
            self._admission_sem.release()

    def process_request(self, request, client_address):
        if not self._admission_sem.acquire(blocking=False):
            try:
                request.settimeout(0.5)
                body = b'{"error": "Server busy, too many concurrent connections"}'
                resp = (
                    b"HTTP/1.1 503 Service Unavailable\r\n"
                    b"Content-Type: application/json; charset=utf-8\r\n"
                    b"Retry-After: 2\r\n"
                    b"Connection: close\r\n"
                    + f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
                    + body
                )
                request.sendall(resp)
                try:
                    request.shutdown(socket.SHUT_WR)
                except OSError:
                    pass
            except OSError:
                pass
            finally:
                self.close_request(request)
            return
        try:
            self._executor.submit(self._run_request, request, client_address)
        except RuntimeError:
            self._admission_sem.release()
            self.shutdown_request(request)

    def server_close(self):
        try:
            super().server_close()
        finally:
            self._executor.shutdown(wait=False, cancel_futures=True)


class NivisHandler(SimpleHTTPRequestHandler):
    timeout = REQUEST_TIMEOUT_S

    def __init__(self, *args, **kwargs):
        self._req_deadline = 0.0
        self._response_started = False
        super().__init__(*args, directory=os.path.join(ROOT_DIR, "static"), **kwargs)

    def setup(self):
        super().setup()
        self._req_deadline = time.monotonic() + REQUEST_TIMEOUT_S
        self.rfile = _DeadlineReader(self.rfile, self.connection, self._req_deadline)

    def send_response(self, code, message=None):
        self._response_started = True
        super().send_response(code, message)

    def parse_request(self):
        try:
            return super().parse_request()
        except TimeoutError:
            self.close_connection = True
            if not self._response_started:
                if not getattr(self, "request_version", None) or self.request_version == "HTTP/0.9":
                    self.request_version = self.protocol_version
                try:
                    self._send_json({"error": "Request read timed out"}, status=408)
                except OSError:
                    pass
            return False

    def handle_one_request(self):
        self._req_deadline = time.monotonic() + REQUEST_TIMEOUT_S
        self._response_started = False
        if isinstance(self.rfile, _DeadlineReader):
            self.rfile.set_deadline(self._req_deadline)
        try:
            return super().handle_one_request()
        except TimeoutError:
            self.close_connection = True
            if not self._response_started:
                try:
                    self._send_json({"error": "Request read timed out"}, status=408)
                except OSError:
                    pass
        except OSError:
            self.close_connection = True

    def _allowed_hosts(self) -> set[str]:
        hosts = getattr(self.server, "allowed_hosts", None)
        if hosts is not None:
            return hosts
        port = self.server.server_address[1]
        return build_allowed_host_authorities(port)

    def _expected_scheme(self) -> str:
        """
        Determines the externally visible request scheme for strict same-origin checking.
        Defaults to 'http'. Supports explicit NIVIS_EXTERNAL_SCHEME ('http'|'https') or
        X-Forwarded-Proto ONLY when NIVIS_TRUST_PROXY=1 is configured.
        """
        configured = os.environ.get("NIVIS_EXTERNAL_SCHEME", "").strip().lower()
        if configured in ("http", "https"):
            return configured
        if os.environ.get("NIVIS_TRUST_PROXY", "").strip() == "1":
            xfp = (self.headers.get("X-Forwarded-Proto") or "").split(",", 1)[0].strip().lower()
            if xfp in ("http", "https"):
                return xfp
        return "http"

    def _validate_host_and_origin(self) -> tuple[bool, str | None]:
        host_header = (self.headers.get("Host") or "").strip().lower()
        if not host_header or host_header not in self._allowed_hosts():
            return False, "Disallowed Host header (DNS rebinding protection)"

        origin = self.headers.get("Origin")
        if origin is not None:
            origin_clean = origin.strip()
            parsed_origin = urlparse(origin_clean)
            expected_scheme = self._expected_scheme()
            if (
                not origin_clean
                or origin_clean.lower() == "null"
                or parsed_origin.scheme.lower() != expected_scheme
                or not parsed_origin.netloc
                or parsed_origin.netloc.lower() != host_header
            ):
                return False, "Cross-origin or cross-scheme POST rejected"
        return True, None

    def _read_exact_with_deadline(self, length: int) -> bytes:
        buf = bytearray()
        while len(buf) < length:
            chunk = self.rfile.read1(min(length - len(buf), 4096))
            if not chunk:
                break
            buf.extend(chunk)
        return bytes(buf)

    def _drain_with_deadline(self, length: int) -> None:
        remaining = min(length, MAX_DRAIN_BYTES)
        while remaining > 0:
            chunk = self.rfile.read1(min(remaining, 16384))
            if not chunk:
                break
            remaining -= len(chunk)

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
            # Synchronize benchmark generation & reads so concurrent requests never corrupt shared files
            with BENCHMARK_LOCK:
                if not os.path.isfile(report_path):
                    from benchmark_failures import run_benchmark
                    prev_cwd = os.getcwd()
                    try:
                        os.chdir(ROOT_DIR)
                        data = run_benchmark()
                    finally:
                        os.chdir(prev_cwd)
                else:
                    with open(report_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
            return self._send_json(data)

        if path == "/api/sanjaya/geojson":
            with STATE_LOCK:
                snapshot = list(LIVE_LOGGED_EVENTS)
            return self._send_json(build_sanjaya_geojson(snapshot))

        if path == "/api/sanjaya/download":
            with STATE_LOCK:
                snapshot = list(LIVE_LOGGED_EVENTS)
            payload = build_sanjaya_geojson(snapshot)
            raw = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/geo+json")
            self.send_header("Content-Disposition", 'attachment; filename="nivis_odisha_sanjaya.geojson"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if path == "/api/corridors":
            with STATE_LOCK:
                snapshot = list(LIVE_LOGGED_EVENTS)
            return self._send_json({"corridors": ODISHA_NIGHT_CORRIDORS + snapshot})

        if path == "/assets/benchmark_charts.png":
            chart_path = os.path.join(ROOT_DIR, "results", "benchmark_charts.png")
            with BENCHMARK_LOCK:
                if not os.path.isfile(chart_path):
                    self.send_error(404, "File not found")
                    return
                with open(chart_path, "rb") as f:
                    chart_bytes = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(chart_bytes)))
            self.end_headers()
            self.wfile.write(chart_bytes)
            return

        if path == "/assets/nir_pod_schematic.svg":
            return self._send_file(os.path.join(ROOT_DIR, "hardware", "nir_pod_schematic.svg"))

        return super().do_GET()

    def do_POST(self):
        global LIVE_EVENT_SEQ
        parsed = urlparse(self.path)

        if self._req_deadline and time.monotonic() >= self._req_deadline:
            self.close_connection = True
            return self._send_json({"error": "Request read timed out"}, status=408)

        # Host allowlist (DNS rebinding defense) + strict scheme & authority Origin validation
        ok_origin, origin_err = self._validate_host_and_origin()
        if not ok_origin:
            self.close_connection = True
            return self._send_json({"error": origin_err}, status=403)

        content_type = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            self.close_connection = True
            return self._send_json({"error": "Content-Type must be application/json"}, status=415)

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
            if (
                not raw_len
                or len(raw_len) > MAX_CONTENT_LENGTH_DIGITS
                or not raw_len.isascii()
                or not raw_len.isdigit()
            ):
                self.close_connection = True
                return self._send_json({"error": "Invalid Content-Length header"}, status=400)
            length = int(raw_len)

        if length == 0:
            self.close_connection = True
            return self._send_json({"error": "Request body is required"}, status=400)

        if length > MAX_BODY_BYTES:
            self.close_connection = True
            try:
                self._drain_with_deadline(length)
            except (TimeoutError, OSError):
                pass
            return self._send_json({"error": f"Request body too large (max {MAX_BODY_BYTES} bytes)"}, status=413)

        try:
            body = self._read_exact_with_deadline(length)
        except (TimeoutError, OSError):
            self.close_connection = True
            return self._send_json({"error": "Request body read timed out"}, status=408)

        if len(body) != length:
            self.close_connection = True
            return self._send_json({"error": "Incomplete request body"}, status=400)

        try:
            data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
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

            # Domain range validation (reject negative speeds, negative GPS age/accuracy, out-of-range ratios)
            if speed_kmh is not None and not (0.0 <= speed_kmh <= 250.0):
                return self._send_json({"error": "speed_kmh must be between 0 and 250 km/h"}, status=400)
            if not (0.0 <= glare_index <= 1.0):
                return self._send_json({"error": "glare_index must be between 0.0 and 1.0"}, status=400)
            if not (0.0 <= road_contrast <= 1.0):
                return self._send_json({"error": "road_contrast must be between 0.0 and 1.0"}, status=400)
            if not (-0.30 <= grade_fraction <= 0.30):
                return self._send_json({"error": "grade_fraction must be between -0.30 and 0.30"}, status=400)
            if curve_radius_m is not None and not (0.0 < curve_radius_m <= 100000.0):
                return self._send_json({"error": "curve_radius_m must be > 0 and <= 100000 m"}, status=400)
            if posted_limit is not None and not (5.0 <= posted_limit <= 200.0):
                return self._send_json({"error": "posted_speed_limit_kmh must be between 5 and 200 km/h"}, status=400)
            if gps_age_s is not None and not (0.0 <= gps_age_s <= 86400.0):
                return self._send_json({"error": "gps_age_s must be between 0 and 86400 seconds"}, status=400)
            if gps_accuracy_m is not None and not (0.0 <= gps_accuracy_m <= 100000.0):
                return self._send_json({"error": "gps_accuracy_m must be between 0 and 100000 meters"}, status=400)

            vehicle_class, ok_vc = _str_or_default("vehicle_class", "car", set(VEHICLE_PROFILES.keys()))
            weather, ok_w = _str_or_default("weather", "dry", set(WEATHER_FRICTION.keys()))
            sensor_tier, ok_st = _str_or_default("sensor_tier", "tier1_phone_rgb", ALLOWED_SENSOR_TIERS)
            lighting_regime, ok_lr = _str_or_default("lighting_regime", "night_glare", ALLOWED_LIGHTING_REGIMES)
            oncoming_lamp_type, ok_lt = _str_or_default("oncoming_lamp_type", "white_led", ALLOWED_ONCOMING_LAMP_TYPES)
            camera_unass_reason, ok_ur = _str_or_default("camera_unassessable_reason", None)
            raw_live_gps = data.get("live_gps_mode")
            if raw_live_gps is not None and not isinstance(raw_live_gps, bool):
                return self._send_json({"error": "live_gps_mode must be a boolean"}, status=400)
            live_gps_mode = bool(raw_live_gps) if raw_live_gps is not None else False
            if not all((ok_vc, ok_w, ok_st, ok_lr, ok_lt, ok_ur)):
                return self._send_json({"error": "Invalid string/enum parameter in /api/physics request"}, status=400)
            if speed_kmh is None and not live_gps_mode and camera_unass_reason is None:
                return self._send_json(
                    {"error": "speed_kmh is required unless live_gps_mode or camera_unassessable_reason is set"},
                    status=400,
                )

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
                live_gps_mode=live_gps_mode,
                gps_age_s=gps_age_s,
                gps_accuracy_m=gps_accuracy_m,
            )
            return self._send_json(res.to_dict())

        if parsed.path == "/api/sanjaya/revoke":
            raw_key = data.get("idempotency_key")
            if not isinstance(raw_key, str):
                return self._send_json(
                    {"error": "A non-empty string idempotency_key (max 128 chars) is required"},
                    status=400,
                )
            idempotency_key = raw_key.strip()
            if not idempotency_key or len(idempotency_key) > MAX_IDEMPOTENCY_KEY_LEN:
                return self._send_json(
                    {"error": "A non-empty string idempotency_key (max 128 chars) is required"},
                    status=400,
                )
            with STATE_LOCK:
                purged = _revoke_live_event_locked(idempotency_key)
                total_logs = len(LIVE_LOGGED_EVENTS)
            return self._send_json({"status": "revoked", "purged": purged, "total_live_logs": total_logs})

        if parsed.path == "/api/sanjaya/log":
            raw_key = data.get("idempotency_key")
            if not isinstance(raw_key, str):
                return self._send_json(
                    {"error": "A non-empty string idempotency_key (max 128 chars) is required"},
                    status=400,
                )
            idempotency_key = raw_key.strip()
            if not idempotency_key or len(idempotency_key) > MAX_IDEMPOTENCY_KEY_LEN:
                return self._send_json(
                    {"error": "A non-empty string idempotency_key (max 128 chars) is required"},
                    status=400,
                )

            dup_resp = None
            was_revoked = False
            with STATE_LOCK:
                if idempotency_key in REVOKED_IDEMPOTENCY_KEYS:
                    was_revoked = True
                elif idempotency_key in LOG_IDEMPOTENCY_INDEX:
                    dup_resp = {
                        "status": "duplicate",
                        "duplicate": True,
                        "event": dict(LOG_IDEMPOTENCY_INDEX[idempotency_key]),
                        "total_live_logs": len(LIVE_LOGGED_EVENTS),
                    }
            if was_revoked:
                return self._send_json({"error": "Log consent revoked for this idempotency_key", "revoked": True}, status=409)
            if dup_resp is not None:
                return self._send_json(dup_resp)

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

            if has_valid_coords and not fallback_match and not gps_consent_granted:
                return self._send_json(
                    {"error": "Affirmative gps_consent=true is required to store non-fallback coordinates"},
                    status=400,
                )

            speed_val = _parse_optional_float(data.get("speed_kmh"))
            if speed_val is not None and not (0.0 <= speed_val <= 250.0):
                speed_val = None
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

            dup_resp = None
            was_revoked = False
            event_copy = None
            total_logs = 0
            with STATE_LOCK:
                if idempotency_key in REVOKED_IDEMPOTENCY_KEYS:
                    was_revoked = True
                elif idempotency_key in LOG_IDEMPOTENCY_INDEX:
                    dup_resp = {
                        "status": "duplicate",
                        "duplicate": True,
                        "event": dict(LOG_IDEMPOTENCY_INDEX[idempotency_key]),
                        "total_live_logs": len(LIVE_LOGGED_EVENTS),
                    }
                else:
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
                    _record_live_event_locked(event, idempotency_key)
                    event_copy = dict(event)
                    total_logs = len(LIVE_LOGGED_EVENTS)

            if was_revoked:
                return self._send_json({"error": "Log consent revoked for this idempotency_key", "revoked": True}, status=409)
            if dup_resp is not None:
                return self._send_json(dup_resp)
            return self._send_json({"status": "logged", "duplicate": False, "event": event_copy, "total_live_logs": total_logs})

        self.send_error(404, "Endpoint not found")

    def log_message(self, format, *args):
        # Clean concise server logs
        pass


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = BoundedThreadingHTTPServer(("0.0.0.0", port), NivisHandler)
    print("=" * 72)
    print(f" NIVIS Offline Mobile PWA & Audit Server running! (workers={MAX_CONCURRENT_WORKERS})")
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
