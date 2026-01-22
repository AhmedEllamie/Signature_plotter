#!/usr/bin/env python3
"""
Local server: Signature Pad (SVG) -> G-code -> UUNA Printer upload + execute.

Serves the Signature Pad demo from `signaturepad/signature_pad/docs/` and exposes:
  - POST /api/convert : Convert SVG to G-code and return it
  - POST /api/print   : Convert SVG to G-code, upload to printer, then send TCP trigger

Run:
  python signature_printer_server.py --port 8000

Then open:
  http://localhost:8000/index.html
  http://localhost:8000/a4-example.html
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import sys
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

ROOT_DIR = Path(__file__).resolve().parent
DEFAULT_DOCS_DIR = ROOT_DIR / "signaturepad" / "signature_pad" / "docs"
WIRESHARK_DIR = ROOT_DIR / "wireshark"
LAST_SVG_PATH = WIRESHARK_DIR / "last_signature.svg"
LAST_GCODE_PATH = WIRESHARK_DIR / "last_signature.gcode"

# Import the existing conversion/sending scripts from the repo.
sys.path.insert(0, str(WIRESHARK_DIR))

try:
    import svg_to_gcode  # type: ignore
except Exception as e:  # pragma: no cover
    svg_to_gcode = None
    _SVG_TO_GCODE_IMPORT_ERROR = e

try:
    import send_gcode_example  # type: ignore
except Exception as e:  # pragma: no cover
    send_gcode_example = None
    _SEND_GCODE_IMPORT_ERROR = e


def _send_json(handler: SimpleHTTPRequestHandler, status: int, payload: Dict[str, Any]) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class SignaturePrinterHandler(SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        # Convenience CORS: lets you call the API even if you open the HTML via file://
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/api/health":
            _send_json(
                self,
                200,
                {
                    "ok": True,
                    "server_file": str(Path(__file__).resolve()),
                    "root_dir": str(ROOT_DIR),
                    "wireshark_dir": str(WIRESHARK_DIR),
                    "saved_svg": str(LAST_SVG_PATH),
                    "saved_gcode": str(LAST_GCODE_PATH),
                    "saved_svg_exists": LAST_SVG_PATH.exists(),
                    "saved_gcode_exists": LAST_GCODE_PATH.exists(),
                    "cwd": os.getcwd(),
                    "python": sys.version,
                },
            )
            return
        super().do_GET()

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b""
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception as e:
            raise ValueError("Invalid JSON body: {}".format(e))

    def do_POST(self) -> None:
        if self.path not in ("/api/convert", "/api/print"):
            _send_json(self, 404, {"ok": False, "error": "Not found"})
            return

        try:
            payload = self._read_json_body()
        except Exception as e:
            _send_json(self, 400, {"ok": False, "error": str(e)})
            return

        svg = payload.get("svg")
        if not svg or not isinstance(svg, str):
            _send_json(self, 400, {"ok": False, "error": "Missing 'svg' string"})
            return

        if svg_to_gcode is None:
            _send_json(
                self,
                500,
                {
                    "ok": False,
                    "error": "Failed to import wireshark/svg_to_gcode.py",
                    "details": str(_SVG_TO_GCODE_IMPORT_ERROR),
                    "hint": "Install deps: pip install svgpathtools",
                },
            )
            return

        options = payload.get("options") or {}
        try:
            auto_fit_a4 = bool(options.get("autoFitA4", True))
            margin_mm = float(options.get("marginMm", 10.0))
            invert_y = bool(options.get("invertY", True))
            # Default ON: you reported right/left flip. Toggle off in UI if your printer doesn't need it.
            invert_x = bool(options.get("invertX", True))
            disconnection_threshold = float(options.get("disconnectionThreshold", 5.0))
            samples_per_path = int(options.get("samples", 100))
            connect_paths_threshold = float(options.get("connectPathsThreshold", 0.5))

            rapid_feedrate = int(options.get("rapidFeedrate", 6000))
            draw_feedrate = int(options.get("drawFeedrate", 5000))
            pen_down_extrusion = float(options.get("penDownExtrusion", 8.0))
            pen_up_extrusion = float(options.get("penUpExtrusion", 4.0))
        except Exception as e:
            _send_json(self, 400, {"ok": False, "error": "Invalid options: {}".format(e)})
            return

        tmp_svg_path: Optional[str] = None
        try:
            # Support clients that accidentally send a data URL instead of raw SVG
            if svg.startswith("data:image/svg+xml;base64,"):
                import base64
                b64 = svg.split(",", 1)[1]
                svg = base64.b64decode(b64).decode("utf-8", errors="replace")

            # IMPORTANT: keep input/output in the same folder as the scripts (wireshark/)
            # so relative references and debugging are straightforward.
            WIRESHARK_DIR.mkdir(parents=True, exist_ok=True)
            LAST_SVG_PATH.write_text(svg, encoding="utf-8")
            tmp_svg_path = str(LAST_SVG_PATH)

            # Pre-flight diagnostics: check SVG before conversion
            svg_lower = svg.lower()
            path_count = svg_lower.count("<path")
            circle_count = svg_lower.count("<circle")
            rect_count = svg_lower.count("<rect")

            parsed_paths_len = None
            parsed_error = None
            try:
                from svgpathtools import svg2paths as _svg2paths  # type: ignore
                _paths, _attrs = _svg2paths(tmp_svg_path)
                parsed_paths_len = len(_paths)
            except Exception as pe:
                parsed_error = str(pe)

            gcode = svg_to_gcode.svg_to_gcode(
                svg_file=tmp_svg_path,
                output_file=str(LAST_GCODE_PATH),
                auto_fit_a4=auto_fit_a4,
                margin_mm=margin_mm,
                invert_y=invert_y,
                invert_x=invert_x,
                rapid_feedrate=rapid_feedrate,
                draw_feedrate=draw_feedrate,
                pen_down_extrusion=pen_down_extrusion,
                pen_up_extrusion=pen_up_extrusion,
                samples_per_path=samples_per_path,
                disconnection_threshold=disconnection_threshold,
                connect_paths_threshold=connect_paths_threshold,
                raise_on_error=True,
            )
            if not gcode:
                raise RuntimeError(
                    "SVG->G-code conversion returned empty output "
                    "(paths in SVG text: {}, circles: {}, rects: {}; svg2paths parsed paths: {}; svg2paths error: {}).".format(
                        path_count,
                        circle_count,
                        rect_count,
                        parsed_paths_len,
                        parsed_error,
                    )
                )
        except Exception as e:
            error_msg = str(e)
            # Include pre-flight diagnostic info if available (from variables set before conversion)
            saved_svg_exists = LAST_SVG_PATH.exists()
            saved_gcode_exists = LAST_GCODE_PATH.exists()
            diag = {}
            try:
                if 'path_count' in locals():
                    diag["svg_paths_count"] = path_count
                    diag["svg_circles_count"] = circle_count
                    diag["svg_rects_count"] = rect_count
                    diag["svg2paths_parsed_count"] = parsed_paths_len
                    diag["svg2paths_error"] = parsed_error
            except:
                pass  # Variables not set if exception happened earlier
            _send_json(
                self,
                500,
                {
                    "ok": False,
                    "error": "Conversion failed: {}".format(error_msg),
                    "saved_svg": str(LAST_SVG_PATH),
                    "saved_svg_exists": saved_svg_exists,
                    "saved_gcode": str(LAST_GCODE_PATH),
                    "saved_gcode_exists": saved_gcode_exists,
                    **diag,
                },
            )
            return
        finally:
            # We intentionally keep the files in wireshark/ for debugging and reuse.
            pass

        if self.path == "/api/convert":
            _send_json(
                self,
                200,
                {
                    "ok": True,
                    "gcode": gcode,
                    "used": {"invertX": invert_x, "invertY": invert_y},
                    "saved_svg": str(LAST_SVG_PATH),
                    "saved_gcode": str(LAST_GCODE_PATH),
                },
            )
            return

        # /api/print: upload + execute
        if send_gcode_example is None:
            _send_json(
                self,
                500,
                {
                    "ok": False,
                    "error": "Failed to import wireshark/send_gcode_example.py",
                    "details": str(_SEND_GCODE_IMPORT_ERROR),
                    "hint": "Install deps: pip install requests",
                },
            )
            return

        printer_ip = payload.get("printerIp") or payload.get("printer_ip") or payload.get("printerIP")
        if not printer_ip or not isinstance(printer_ip, str):
            _send_json(
                self,
                400,
                {"ok": False, "error": "Missing 'printerIp' (example: 192.168.48.102)"},
            )
            return

        try:
            file_number = int(payload.get("fileNumber", 10))
            tcp_port = int(payload.get("tcpPort", 9000))
            clear_path = payload.get("clearPath", "/")
        except Exception as e:
            _send_json(self, 400, {"ok": False, "error": "Invalid printer settings: {}".format(e)})
            return

        try:
            resp = send_gcode_example.send_gcode(
                printer_ip=printer_ip,
                gcode_content=gcode,
                clear_path=clear_path,
                auto_execute=False,
                file_number=file_number,
                send_tcp_trigger_after=True,
                tcp_port=tcp_port,
            )

            status_code = getattr(resp, "status_code", None) if resp is not None else None
            resp_text = getattr(resp, "text", None) if resp is not None else None

            _send_json(
                self,
                200,
                {
                    "ok": True,
                    "upload": {
                        "status_code": status_code,
                        "response_text": (resp_text[:500] if isinstance(resp_text, str) else resp_text),
                    },
                    "saved_svg": str(LAST_SVG_PATH),
                    "saved_gcode": str(LAST_GCODE_PATH),
                    "used": {
                        "printerIp": printer_ip,
                        "fileNumber": file_number,
                        "tcpPort": tcp_port,
                        "invertX": invert_x,
                        "invertY": invert_y,
                    },
                },
            )
        except Exception as e:
            _send_json(self, 500, {"ok": False, "error": "Upload/trigger failed: {}".format(e)})


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve signature pad + print via UUNA printer")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    parser.add_argument(
        "--docs-dir",
        default=str(DEFAULT_DOCS_DIR),
        help="Directory to serve static files from (default: signaturepad/signature_pad/docs)",
    )
    args = parser.parse_args()

    docs_dir = Path(args.docs_dir).resolve()
    if not docs_dir.exists():
        print("ERROR: docs directory not found: {}".format(docs_dir))
        return 2

    handler_cls = functools.partial(SignaturePrinterHandler, directory=str(docs_dir))
    httpd = ThreadingHTTPServer((args.host, args.port), handler_cls)

    print("Serving: {}".format(docs_dir))
    print("Listening on: http://{}:{}/".format(args.host, args.port))
    print("Open: http://{}:{}/index.html".format(args.host, args.port))
    print("Open: http://{}:{}/a4-example.html".format(args.host, args.port))
    print("Health: http://{}:{}/api/health".format(args.host, args.port))
    print("")
    print("Dependencies:")
    print("  - svg_to_gcode.py requires: svgpathtools")
    print("  - send_gcode_example.py requires: requests")
    print("")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

