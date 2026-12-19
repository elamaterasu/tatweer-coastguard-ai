import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from functools import partial
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import io
import json
from pathlib import Path
import socket
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4
from zipfile import ZipFile

from PIL import Image, PngImagePlugin

from backend.waste_reports import DEFAULT_REGION, MAX_BODY, Reports
from backend.waste_server import Handler, REPORTS


@contextmanager
def serve(database, review_token=""):
    handler = partial(Handler, reports=Reports(database), region=DEFAULT_REGION, review_token=review_token)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def request(port, method="GET", path=REPORTS, payload=None, headers=None):
    connection = HTTPConnection("127.0.0.1", port, timeout=8)
    try:
        body = json.dumps(payload) if payload is not None else None
        connection.request(method, path, body=body, headers={"Content-Type": "application/json", **(headers or {})})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def submission():
    photo = io.BytesIO()
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("PrivateLocation", "hidden source GPS")
    exif = Image.Exif()
    exif[270] = "private EXIF caption"
    Image.new("RGB", (72, 48), "green").save(photo, "PNG", pnginfo=metadata, exif=exif)
    return {
        "requestKey": uuid4().hex,
        "description": "Plastic bottles near the beach entrance",
        "latitude": 24.14,
        "longitude": 52.56,
        "photoData": base64.b64encode(photo.getvalue()).decode(),
        "photoType": "image/png",
    }


class WasteServerTest(unittest.TestCase):
    @patch.dict("os.environ", RENDER="true", RENDER_EXTERNAL_HOSTNAME="demo.onrender.com")
    def test_render_https_requires_matching_host_and_staff_token(self):
        handler = object.__new__(Handler)
        handler.connection = None
        handler.client_address = ("10.0.0.1", 1234)
        handler.review_token = "test-only"
        handler.headers = {"Host": "demo.onrender.com", "X-Forwarded-Proto": "https"}
        self.assertTrue(handler.secure_connection())
        self.assertFalse(handler.reviewer())
        handler.headers["Authorization"] = "Bearer test-only"
        self.assertTrue(handler.reviewer())
        with patch.dict("os.environ", RENDER="false"):
            self.assertFalse(handler.reviewer())
        handler.headers["Host"] = "other.example"
        self.assertFalse(handler.reviewer())
        handler.headers = {"Host": "demo.onrender.com", "Authorization": "Bearer test-only"}
        self.assertFalse(handler.reviewer())

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "reports.sqlite3"

    def test_submit_concurrent_retry_restart_and_photo_metadata(self):
        payload = submission()
        with serve(self.database) as port:
            self.assertEqual(request(port), (200, b"[]"))
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: request(port, "POST", payload=payload), range(2)))
            self.assertEqual(sorted(status for status, _ in results), [200, 201])
            report = json.loads(results[0][1])
            self.assertEqual(report, json.loads(results[1][1]))
            self.assertEqual(report["evidenceStatus"], "Reported")
            self.assertEqual(report["cleanupStatus"], "Open")
            self.assertEqual(report["latitude"], payload["latitude"])
            self.assertEqual(report["longitude"], payload["longitude"])
            self.assertEqual(report["description"], payload["description"])
            self.assertNotIn("requestKey", report)
            self.assertNotIn("fingerprint", report)
            self.assertEqual(request(port, "POST", payload={**payload, "description": "changed"})[0], 409)

        with serve(self.database) as port:
            self.assertEqual(json.loads(request(port)[1]), [report])
            status, body = request(port, path=report["photoUrl"])
            self.assertEqual(status, 200)
            with Image.open(io.BytesIO(body)) as image:
                self.assertEqual(image.format, "JPEG")
                self.assertEqual(image.size, (72, 48))
                self.assertFalse(image.getexif())
            self.assertNotIn(b"hidden source GPS", body)
            self.assertEqual(request(port, "POST", payload=payload)[0], 200)

    def test_invalid_and_interrupted_uploads_publish_nothing(self):
        payload = submission()
        with serve(self.database) as port:
            for changed in (
                {"latitude": "24.14"}, {"latitude": 91}, {"longitude": float("nan")},
                {"description": "  "}, {"description": "a" * 281}, {"photoType": "image/jpeg"},
                {"photoData": "not base64"}, {"photoData": base64.b64encode(b"fake PNG").decode()},
            ):
                with self.subTest(changed=changed):
                    self.assertEqual(request(port, "POST", payload={**payload, **changed})[0], 400)
            with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
                sock.sendall(f"POST {REPORTS} HTTP/1.0\r\nContent-Type: application/json\r\n"
                             f"Content-Length: {MAX_BODY + 1}\r\n\r\n".encode())
                self.assertIn(b"413", sock.recv(128))
            full_body = json.dumps(payload).encode()
            with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
                sock.sendall(f"POST {REPORTS} HTTP/1.0\r\nContent-Type: application/json\r\n"
                             f"Content-Length: {len(full_body)}\r\n\r\n".encode() + full_body[:20])
                sock.shutdown(socket.SHUT_WR)
                self.assertIn(b"400", sock.recv(128))
            self.assertEqual(request(port), (200, b"[]"))
            self.assertEqual(request(port, "POST", payload=payload)[0], 201)

    def test_jpeg_and_webp_uploads(self):
        with serve(self.database) as port:
            for format_name in ("JPEG", "WEBP"):
                with self.subTest(format_name=format_name):
                    image = io.BytesIO()
                    Image.new("RGB", (72, 48), "green").save(image, format_name)
                    payload = {
                        **submission(), "photoType": f"image/{format_name.lower()}",
                        "photoData": base64.b64encode(image.getvalue()).decode(),
                    }
                    self.assertEqual(request(port, "POST", payload=payload)[0], 201)

    def test_aborted_response_can_disconnect_during_headers_or_body(self):
        for where in ("end_headers", "wfile.write"):
            with self.subTest(where=where):
                handler = Mock()
                target = handler
                for part in where.split("."):
                    target = getattr(target, part)
                target.side_effect = ConnectionAbortedError("Peer disconnected")
                Handler.send(handler, b"{}", "application/json")
                target.assert_called_once()

    def test_multi_photo_submission_is_atomic_and_retry_safe(self):
        payload = submission()
        photo = {name: payload.pop(name) for name in ("photoType", "photoData")}
        payload["photos"] = [photo, {**photo, "photoData": "damaged"}]
        visitor = {"Cookie": f"tatweer_waste_visitor={uuid4().hex}"}
        with serve(self.database) as port:
            self.assertEqual(request(port, "POST", payload=payload, headers=visitor)[0], 400)
            self.assertEqual(request(port), (200, b"[]"))
            payload["photos"][1] = photo
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: request(port, "POST", payload=payload, headers=visitor), range(2)))
            self.assertEqual(sorted(status for status, _ in results), [200, 201])
            report = json.loads(results[0][1])
            self.assertEqual(report, json.loads(results[1][1]))
            self.assertEqual(len(report["photoUrls"]), 2)
            for url in report["photoUrls"]:
                status, image = request(port, path=url)
                self.assertEqual(status, 200)
                with Image.open(io.BytesIO(image)) as sanitized:
                    self.assertFalse(sanitized.getexif())
            self.assertEqual(request(port, path=report["photoUrl"] + "/3")[0], 404)
            self.assertEqual(request(port, "POST", payload={**payload, "photos": [photo]}, headers=visitor)[0], 409)

    def test_followup_review_restart_undo_and_consent_export(self):
        owner = {"Cookie": f"tatweer_waste_visitor={uuid4().hex}"}
        visitor = {"Cookie": f"tatweer_waste_visitor={uuid4().hex}"}
        authorization = {"Authorization": "Bearer reviewer-test"}
        payload = submission()
        photo = {name: payload.pop(name) for name in ("photoType", "photoData")}
        payload.update(photos=[photo, photo], modelConsent=True)

        def action(port, path, kind, credentials, **values):
            return request(port, "POST", path,
                           {"requestKey": uuid4().hex, "kind": kind, **values}, credentials)

        with serve(self.database, "reviewer-test") as port:
            status, body = request(port, "POST", payload=payload, headers=owner)
            self.assertEqual(status, 201)
            report = json.loads(body)
            path = f"{REPORTS}/{report['id']}"
            observations, review = path + "/observations", path + "/review"
            self.assertEqual(action(port, review, "clean", visitor)[0], 403)
            self.assertEqual(request(port, path="/api/waste/review/export")[0], 403)
            self.assertEqual(action(port, observations, "visible", {})[0], 403)
            self.assertEqual(json.loads(action(port, observations, "visible", owner)[1])["evidenceStatus"], "Reported")
            followup = {"requestKey": uuid4().hex, "kind": "visible", "note": "Still here"}
            first = request(port, "POST", observations, followup, visitor)
            retry = request(port, "POST", observations, followup, visitor)
            self.assertEqual((first[0], retry[0]), (201, 200))
            self.assertEqual(first[1], retry[1])
            self.assertEqual(json.loads(retry[1])["evidenceStatus"], "Corroborated")
            removed = json.loads(action(port, observations, "removed", visitor, photo=photo)[1])
            self.assertEqual(removed["cleanupStatus"], "Open")
            self.assertEqual(request(port, path=removed["history"][-1]["photoUrl"])[0], 200)
            self.assertNotIn("source", removed["history"][0])
            self.assertEqual(action(port, review, "verify", authorization)[0], 201)
            self.assertEqual(action(port, review, "category", authorization, category="Plastic")[0], 201)
            status, body = action(port, review, "clean", authorization, photo=photo)
            self.assertEqual(status, 201)
            cleaned = json.loads(body)
            self.assertEqual(cleaned["cleanupStatus"], "Cleaned up")
            self.assertEqual(cleaned["history"][0]["source"], "Original reporter")
            self.assertTrue(cleaned["history"][1]["source"].startswith("Visitor "))
            self.assertEqual(cleaned["history"][-1]["source"], "Reviewer")
            self.assertEqual(json.loads(request(port, path=path)[1])["photoUrls"], report["photoUrls"])

        with serve(self.database, "reviewer-test") as port:
            persisted = json.loads(request(port, path=path)[1])
            self.assertEqual(persisted["cleanupStatus"], "Cleaned up")
            self.assertNotIn("category", persisted)
            self.assertNotIn("modelConsent", persisted)
            self.assertEqual(persisted["photoUrls"], report["photoUrls"])
            status, saved_zip = request(port, path=path + "/summary")
            self.assertEqual(status, 200)
            with ZipFile(io.BytesIO(saved_zip)) as archive:
                self.assertEqual(len(archive.namelist()), 5)
                self.assertEqual(json.loads(archive.read("manifest.json"))[0]["id"], report["id"])
            status, data_zip = request(port, path="/api/waste/review/export", headers=authorization)
            self.assertEqual(status, 200)
            with ZipFile(io.BytesIO(data_zip)) as archive:
                manifest = json.loads(archive.read("manifest.json"))
                self.assertEqual(manifest[0]["category"], "Plastic")
                self.assertEqual(len(manifest[0]["files"]), 2)
                self.assertNotIn("modelConsent", manifest[0])
                self.assertNotIn("history", manifest[0])
            self.assertEqual(request(port, "POST", path + "/withdraw-consent", {}, visitor)[0], 403)
            self.assertEqual(request(port, "POST", path + "/withdraw-consent", {}, owner)[0], 200)
            status, excluded_zip = request(port, path="/api/waste/review/export", headers=authorization)
            self.assertEqual(status, 200)
            with ZipFile(io.BytesIO(excluded_zip)) as archive:
                self.assertEqual(json.loads(archive.read("manifest.json")), [])
            reopened = json.loads(action(port, review, "reopen", authorization)[1])
            self.assertEqual(reopened["cleanupStatus"], "Open")
            undone = json.loads(action(port, review, "undo", authorization)[1])
            self.assertEqual(undone["cleanupStatus"], "Cleaned up")
            self.assertTrue(undone["history"][-2]["undone"])

    def test_removal_report_is_pending_and_deduplicated_until_approval(self):
        token = uuid4().hex
        reviewer = {"Authorization": f"Bearer {token}"}
        visitor = {"Cookie": f"tatweer_waste_visitor={uuid4().hex}"}
        other = {"Cookie": f"tatweer_waste_visitor={uuid4().hex}"}
        first = {"kind": "removed", "requestKey": uuid4().hex, "note": "The beach is clear."}

        with serve(self.database, token) as port:
            status, body = request(port, "POST", payload=submission())
            self.assertEqual(status, 201)
            path = f"{REPORTS}/{json.loads(body)['id']}"
            with ThreadPoolExecutor(max_workers=2) as pool:
                snapshots = list(pool.map(lambda observation: request(
                    port, "POST", path + "/observations", observation, visitor,
                ), [first, {**first, "requestKey": uuid4().hex}]))
            self.assertEqual(sorted(status for status, _ in snapshots), [200, 201])
            pending = json.loads(snapshots[0][1])
            self.assertTrue(pending["cleanupPending"])
            self.assertTrue(pending["cleanupReportedByVisitor"])
            self.assertEqual(pending["cleanupStatus"], "Open")
            self.assertEqual(len(pending["history"]), 1)

        with serve(self.database, token) as port:
            pending = json.loads(request(port, path=path, headers=visitor)[1])
            self.assertTrue(pending["cleanupReportedByVisitor"])
            self.assertFalse(json.loads(request(port, path=path, headers=other)[1])["cleanupReportedByVisitor"])
            self.assertEqual(request(port, path="/api/waste/review")[0], 403)
            queue = json.loads(request(port, path="/api/waste/review", headers=reviewer)[1])
            self.assertTrue(queue[0]["cleanupPending"])
            status, body = request(port, "POST", path + "/review",
                                   {"kind": "clean", "requestKey": uuid4().hex}, reviewer)
            self.assertEqual(status, 201)
            self.assertEqual(json.loads(body)["cleanupStatus"], "Cleaned up")
            self.assertFalse(json.loads(body)["cleanupPending"])
            self.assertEqual(request(port, "POST", path + "/observations",
                                     {**first, "requestKey": uuid4().hex}, visitor)[0], 400)
            self.assertEqual(request(port, "POST", path + "/review",
                                     {"kind": "reopen", "requestKey": uuid4().hex}, reviewer)[0], 201)
            status, body = request(port, "POST", path + "/observations",
                                   {**first, "requestKey": uuid4().hex}, visitor)
            self.assertEqual(status, 201)
            self.assertTrue(json.loads(body)["cleanupPending"])
            self.assertEqual([event["kind"] for event in json.loads(body)["history"]],
                             ["removed", "clean", "reopen", "removed"])

    def test_w1_database_opens_without_photo_migration(self):
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("""
                CREATE TABLE reports (
                    id TEXT PRIMARY KEY, request_key TEXT NOT NULL UNIQUE,
                    fingerprint TEXT NOT NULL, observed_at TEXT NOT NULL, latitude REAL NOT NULL,
                    longitude REAL NOT NULL, description TEXT NOT NULL, evidence_status TEXT NOT NULL,
                    cleanup_status TEXT NOT NULL, photo BLOB NOT NULL
                )
            """)
            buffer = io.BytesIO()
            Image.new("RGB", (72, 48), "green").save(buffer, "JPEG")
            photo = buffer.getvalue()
            report_id = uuid4().hex
            connection.execute("""
                INSERT INTO reports VALUES (?, ?, 'legacy', '2026-12-09T12:00:00+00:00',
                    24.14, 52.56, 'Legacy report', 'Reported', 'Open', ?)
            """, (report_id, uuid4().hex, photo))
        with serve(self.database) as port:
            status, body = request(port, path=f"{REPORTS}/{report_id}")
            self.assertEqual(status, 200)
            legacy = json.loads(body)
            self.assertEqual(legacy["photoUrls"], [legacy["photoUrl"]])
            self.assertEqual(legacy["history"], [])
            self.assertEqual(request(port, path=legacy["photoUrl"]), (200, photo))

    def test_duplicate_link_and_dismissal_can_be_restored(self):
        authorization = {"Authorization": "Bearer reviewer-test"}
        with serve(self.database, "reviewer-test") as port:
            reports = [json.loads(request(port, "POST", payload=submission())[1]) for _ in range(2)]
            first, second = (report["id"] for report in reports)

            def decide(report_id, kind, **values):
                return request(port, "POST", f"{REPORTS}/{report_id}/review",
                               {"requestKey": uuid4().hex, "kind": kind, **values}, authorization)

            self.assertEqual(decide(first, "dismiss")[0], 400)
            self.assertEqual(decide(first, "duplicate", target=first, note="Same site")[0], 400)
            self.assertEqual(decide(first, "duplicate", target=second, note="Same site")[0], 201)
            self.assertEqual(decide(second, "duplicate", target=first, note="Same site")[0], 400)
            duplicate = json.loads(request(port, path=f"{REPORTS}/{first}")[1])
            self.assertEqual((duplicate["evidenceStatus"], duplicate["duplicateOf"]), ("Duplicate", second))
            restored = json.loads(decide(first, "undo")[1])
            self.assertEqual((restored["evidenceStatus"], restored["duplicateOf"]), ("Reported", None))
            dismissed = json.loads(decide(first, "dismiss", note="Another site")[1])
            self.assertEqual(dismissed["evidenceStatus"], "Dismissed")
            restored = json.loads(decide(first, "restore")[1])
            self.assertEqual(restored["evidenceStatus"], "Reported")
            self.assertEqual(len(restored["history"]), 4)


if __name__ == "__main__":
    unittest.main()
