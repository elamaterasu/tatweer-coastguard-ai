"""Serve the local waste dashboard and its shared reports."""

import argparse
from functools import partial
from hashlib import sha256
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from mimetypes import guess_type
import os
from pathlib import Path
import re
from secrets import compare_digest
import sqlite3
import ssl
from urllib.parse import urlsplit
from uuid import uuid4

from .waste_reports import DEFAULT_REGION, KEY, MAX_BODY, InvalidReport, Reports, SubmissionConflict

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "frontend" / "dist" / "waste" / "browser"
REPORTS = "/api/waste/reports"
REPORT_PATH = re.compile(rf"{REPORTS}/([a-f0-9]{{32}})(?:/(.*))?")
EVENT_PHOTO = re.compile(r"history/([1-9][0-9]{0,17})/photo")
PHOTO = re.compile(r"photo(?:/([2-4]))?")
VISITOR_COOKIE = "tatweer_waste_visitor"


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, reports: Reports, region: tuple, review_token: str = "", **kwargs):
        self.reports = reports
        self.region = region
        self.review_token = review_token
        super().__init__(*args, **kwargs)

    def send(self, body: bytes, content_type: str, status: int = 200, headers=()) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            for name, value in headers:
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            pass

    def send_json(self, value, status: int = 200) -> None:
        self.send(json.dumps(value).encode(), "application/json", status)

    def visitor(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get(VISITOR_COOKIE)
        except CookieError:
            return None
        if cookie and KEY.fullmatch(cookie.value):
            return sha256(cookie.value.encode()).hexdigest()
        return None

    def secure_connection(self):
        # Render terminates TLS before forwarding to the container.
        host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
        return isinstance(self.connection, ssl.SSLSocket) or (
            os.environ.get("RENDER") == "true" and bool(host)
            and self.headers.get("Host", "").lower() == host.lower()
            and self.headers.get("X-Forwarded-Proto", "").lower() == "https"
        )

    def staff_connection(self):
        return self.client_address[0] == "127.0.0.1" or self.secure_connection()

    def reviewer(self):
        authorization = self.headers.get("Authorization", "")
        return (
            self.staff_connection() and bool(self.review_token)
            and compare_digest(authorization.encode(), f"Bearer {self.review_token}".encode())
        )

    def require_reviewer(self):
        if not self.reviewer():
            raise PermissionError("Reviewer access requires the configured token on desktop loopback or trusted HTTPS.")

    def download(self, value: bytes, filename: str):
        self.send(value, "application/zip", headers=(("Content-Disposition", f'attachment; filename="{filename}"'),))

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        try:
            if path == REPORTS:
                self.send_json(self.reports.list())
            elif path == "/api/waste/visitor":
                headers = ()
                if self.visitor() is None:
                    secure = "; Secure" if self.secure_connection() else ""
                    headers = (("Set-Cookie", f"{VISITOR_COOKIE}={uuid4().hex}; Path=/api/waste; "
                               f"Max-Age=31536000; HttpOnly; SameSite=Strict{secure}"),)
                self.send(b"{}", "application/json", headers=headers)
            elif path == "/api/waste/region":
                self.send_json(self.region)
            elif path == "/api/waste/review":
                self.require_reviewer()
                self.send_json(self.reports.list())
            elif path == "/api/waste/review/export":
                self.require_reviewer()
                self.download(self.reports.export(), "eligible-waste-photos.zip")
            elif match := REPORT_PATH.fullmatch(path):
                report_id, action = match.groups()
                if action is None:
                    self.send_json(self.reports.get(report_id, self.visitor(), self.reviewer()))
                elif photo := PHOTO.fullmatch(action):
                    self.send(self.reports.photo(report_id, int(photo[1] or 1)), "image/jpeg")
                elif photo := EVENT_PHOTO.fullmatch(action):
                    self.send(self.reports.photo(report_id, event_id=int(photo[1])), "image/jpeg")
                elif action == "summary":
                    self.download(self.reports.export(report_id), f"waste-report-{report_id}.zip")
                else:
                    raise FileNotFoundError
            elif path.startswith("/api/"):
                raise FileNotFoundError
            else:
                if path in {"/staff", "/staff/"} and (not self.staff_connection() or not self.review_token):
                    raise PermissionError("Staff sign-in needs a configured token and desktop loopback or trusted HTTPS.")
                asset = "index.html" if path in {"/", "/staff", "/staff/"} else path.lstrip("/")
                target = (STATIC / asset).resolve()
                if not target.is_relative_to(STATIC.resolve()) or not target.is_file():
                    raise FileNotFoundError
                self.send(target.read_bytes(), guess_type(target.name)[0] or "application/octet-stream")
        except FileNotFoundError:
            self.send_json({"error": "Page, report, or photo not found."}, 404)
        except PermissionError as error:
            self.send_json({"error": str(error)}, 403)
        except (OSError, sqlite3.Error):
            self.send_json({"error": "Reports are temporarily unavailable."}, 500)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        match = REPORT_PATH.fullmatch(path)
        action = match[2] if match else None
        if path != REPORTS and action not in {"observations", "review", "withdraw-consent"}:
            self.send_json({"error": "Endpoint not found."}, 404)
            return
        origin = self.headers.get("Origin")
        if origin:
            parts = urlsplit(origin)
            if parts.scheme not in ("http", "https") or parts.netloc.lower() != self.headers.get("Host", "").lower():
                self.send_json({"error": "Submit reports from the dashboard."}, 403)
                return
        if self.headers.get_content_type() != "application/json":
            self.send_json({"error": "Submit the report as JSON."}, 415)
            return
        raw_length = self.headers.get("Content-Length", "")
        if not raw_length.isascii() or not raw_length.isdecimal() or len(raw_length) > 10:
            self.send_json({"error": "Invalid upload length."}, 400)
            return
        length = int(raw_length)
        if not 0 < length <= MAX_BODY:
            self.send_json({"error": "The upload is too large or empty. Choose photos totaling up to 20 MB."}, 413)
            return
        try:
            visitor = self.visitor()
            if action == "review":
                self.require_reviewer()
            if action == "observations" and visitor is None:
                raise PermissionError("Enable cookies and reload the dashboard to add an observation.")
            self.connection.settimeout(30)
            body = self.rfile.read(length)
            if len(body) != length:
                raise InvalidReport("The upload was interrupted. Retry the report.")
            payload = json.loads(body)
            if path == REPORTS:
                if visitor is None and isinstance(payload, dict) and ("photos" in payload or payload.get("modelConsent")):
                    raise PermissionError("Enable cookies and reload the dashboard to submit a report.")
                report, created = self.reports.add(payload, visitor)
            elif action == "withdraw-consent":
                report, created = self.reports.withdraw(match[1], visitor, self.reviewer()), False
            else:
                report, created = self.reports.event(match[1], payload, visitor, reviewer=action == "review",
                                                     reviewer_view=self.reviewer())
            self.send_json(report, 201 if created else 200)
        except SubmissionConflict as error:
            self.send_json({"error": str(error)}, 409)
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            self.send_json({"error": "The upload was incomplete. Retry the report."}, 400)
        except InvalidReport as error:
            self.send_json({"error": str(error)}, 400)
        except FileNotFoundError:
            self.send_json({"error": "Report not found."}, 404)
        except PermissionError as error:
            self.send_json({"error": str(error)}, 403)
        except TimeoutError:
            self.send_json({"error": "The upload timed out. Retry the report."}, 408)
        except (OSError, sqlite3.Error):
            self.send_json({"error": "The report could not be saved. Retry the report."}, 500)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--database", type=Path, default=ROOT / "data" / "processed" / "waste" / "reports.sqlite3")
    parser.add_argument("--region", type=float, nargs=4, default=DEFAULT_REGION, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    parser.add_argument("--tls-cert", type=Path)
    parser.add_argument("--tls-key", type=Path)
    args = parser.parse_args()
    west, south, east, north = args.region
    if not (-180 <= west < east <= 180 and -85 <= south < north <= 85):
        parser.error("--region requires valid WEST SOUTH EAST NORTH map bounds")
    if not (STATIC / "index.html").is_file():
        parser.error("Build the waste frontend first with npm --prefix frontend run build:waste")
    if bool(args.tls_cert) != bool(args.tls_key):
        parser.error("--tls-cert and --tls-key must be supplied together")
    scheme = "http"
    context = None
    if args.tls_cert:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(args.tls_cert, args.tls_key)
        scheme = "https"
    handler = partial(Handler, reports=Reports(args.database), region=args.region,
                      review_token=os.environ.get("TATWEER_WASTE_REVIEW_TOKEN", ""))
    with ThreadingHTTPServer((args.host, args.port), handler) as server:
        if context:
            server.socket = context.wrap_socket(server.socket, server_side=True)
        print(f"Tatweer waste dashboard at {scheme}://{args.host}:{server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
