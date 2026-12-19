"""Persist public shoreline reports and their sanitized images in SQLite."""

from base64 import b64decode
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4
from zipfile import ZipFile

from PIL import Image, ImageOps

MAX_PHOTO = 10 * 1024 * 1024
MAX_PHOTOS = 4
MAX_TOTAL = 20 * 1024 * 1024
MAX_BODY = ((MAX_TOTAL + 2) // 3) * 4 + 8192
MAX_PIXELS = 25_000_000
KEY = re.compile(r"[0-9a-f]{32}")
FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
DEFAULT_REGION = (51.55, 23.79, 53.73, 24.62)
OBSERVATIONS = {"visible": "Waste still visible", "removed": "Waste removed / no longer visible"}
ACTIONS = {
    "verify": "Verified", "dismiss": "Dismissed", "duplicate": "Linked duplicate",
    "restore": "Restored evidence status", "plan": "Cleanup planned",
    "clean": "Marked cleaned up", "reopen": "Reopened", "category": "Category updated",
    "undo": "Undid review decision",
}
STATE_FIELDS = ("evidence_status", "cleanup_status", "disposition", "duplicate_of", "category")


class InvalidReport(ValueError):
    """A submission that can be corrected by the reporter."""


class SubmissionConflict(ValueError):
    """A retry key already belongs to different contents."""


def coordinate(value, low: float, high: float) -> float:
    if type(value) not in (int, float) or not low <= value <= high:
        raise InvalidReport("Choose valid map coordinates.")
    return float(value)


def public_photo(encoded: bytes, mime: str) -> bytes:
    try:
        with Image.open(BytesIO(encoded), formats=list(FORMATS)) as source:
            if (
                FORMATS[source.format] != mime or source.width * source.height > MAX_PIXELS
                or getattr(source, "n_frames", 1) != 1
            ):
                raise InvalidReport("Choose a single JPEG, PNG or WebP photo up to 25 megapixels.")
            image = ImageOps.exif_transpose(source)
            image.thumbnail((2048, 2048))
            rgba = image.convert("RGBA")
            clean = Image.new("RGB", rgba.size, "white")
            clean.paste(rgba, mask=rgba.getchannel("A"))
            result = BytesIO()
            clean.save(result, "JPEG", quality=86, optimize=True)
            return result.getvalue()
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise InvalidReport("The photo is damaged or unsupported. Choose a JPEG, PNG or WebP photo.") from error


def object_payload(payload):
    if not isinstance(payload, dict):
        raise InvalidReport("Invalid report.")
    return payload


def request_key(payload):
    key = payload.get("requestKey")
    if not isinstance(key, str) or not KEY.fullmatch(key):
        raise InvalidReport("Missing or invalid submission key.")
    return key


def short_text(value, label, *, required=False, limit=280):
    if not isinstance(value, str) or not int(required) <= len(value.strip()) <= limit:
        raise InvalidReport(f"Enter {label} {'between 1 and' if required else 'up to'} {limit} characters.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise InvalidReport("The text contains invalid characters.") from error
    return value.strip()


def photo_input(entry):
    entry = object_payload(entry)
    mime, data = entry.get("photoType"), entry.get("photoData")
    if not isinstance(mime, str) or mime not in FORMATS.values() or not isinstance(data, str):
        raise InvalidReport("Choose a JPEG, PNG or WebP photo.")
    if len(data) > ((MAX_PHOTO + 2) // 3) * 4:
        raise InvalidReport("Choose a photo no larger than 10 MB.")
    try:
        encoded = b64decode(data, validate=True)
    except ValueError as error:
        raise InvalidReport("The photo upload was incomplete. Choose it again.") from error
    if not 0 < len(encoded) <= MAX_PHOTO:
        raise InvalidReport("Choose a non-empty photo no larger than 10 MB.")
    return mime, encoded


def consent_input(payload):
    value = payload.get("modelConsent", False)
    if type(value) is not bool:
        raise InvalidReport("Invalid photo reuse choice.")
    return value


def fingerprint(values):
    return sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()


def submission(payload):
    payload = object_payload(payload)
    key = request_key(payload)
    description = short_text(payload.get("description"), "a description", required=True)
    lat = coordinate(payload.get("latitude"), -85, 85)
    lon = coordinate(payload.get("longitude"), -180, 180)
    consent = consent_input(payload)
    if "photos" in payload:
        entries = payload["photos"]
        if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_PHOTOS:
            raise InvalidReport("Choose between one and four photos.")
        photos = [photo_input(entry) for entry in entries]
        if sum(len(encoded) for _, encoded in photos) > MAX_TOTAL:
            raise InvalidReport("Choose photos totaling 20 MB or less.")
        digest = fingerprint([description, lat, lon, consent, [
            (mime, sha256(encoded).hexdigest()) for mime, encoded in photos
        ]])
    else:
        mime, encoded = photo_input(payload)
        photos = [(mime, encoded)]
        legacy_digest = sha256(json.dumps([description, lat, lon, mime], ensure_ascii=False).encode())
        legacy_digest.update(encoded)
        digest = legacy_digest.hexdigest()
        if consent:
            digest = fingerprint([digest, consent])
    return key, description, lat, lon, photos, consent, digest


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Reports:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY, request_key TEXT NOT NULL UNIQUE,
                    fingerprint TEXT NOT NULL, observed_at TEXT NOT NULL,
                    latitude REAL NOT NULL, longitude REAL NOT NULL, description TEXT NOT NULL,
                    evidence_status TEXT NOT NULL, cleanup_status TEXT NOT NULL, photo BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS report_details (
                    report_id TEXT PRIMARY KEY REFERENCES reports(id),
                    owner TEXT, disposition TEXT, duplicate_of TEXT REFERENCES reports(id),
                    category TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS report_photos (
                    report_id TEXT NOT NULL REFERENCES reports(id),
                    position INTEGER NOT NULL, photo BLOB NOT NULL, PRIMARY KEY (report_id, position)
                );
                CREATE TABLE IF NOT EXISTS report_events (
                    id INTEGER PRIMARY KEY, report_id TEXT NOT NULL REFERENCES reports(id),
                    request_key TEXT NOT NULL, fingerprint TEXT NOT NULL,
                    occurred_at TEXT NOT NULL, actor TEXT NOT NULL, kind TEXT NOT NULL,
                    note TEXT NOT NULL, photo BLOB, previous TEXT, undone INTEGER NOT NULL DEFAULT 0,
                    UNIQUE (report_id, request_key)
                );
                CREATE INDEX IF NOT EXISTS report_observers ON report_events(report_id, kind, actor);
                CREATE TABLE IF NOT EXISTS reuse_consent (
                    report_id TEXT PRIMARY KEY REFERENCES reports(id),
                    allowed INTEGER NOT NULL
                );
            """)

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def rows(db, suffix="", args=()):
        return db.execute("""
            SELECT reports.id, observed_at, latitude, longitude, description,
                   evidence_status, cleanup_status, report_details.owner, disposition,
                   duplicate_of, COALESCE(category, '') AS category,
                   COALESCE((SELECT MAX(id) FROM report_events WHERE report_id = reports.id
                             AND kind = 'clean' AND undone = 0), 0) AS last_cleanup,
                   EXISTS (SELECT 1 FROM report_events AS observation
                           WHERE observation.report_id = reports.id AND observation.kind = 'removed'
                           AND observation.id > COALESCE((
                               SELECT MAX(id) FROM report_events WHERE report_id = reports.id
                               AND kind = 'clean' AND undone = 0
                           ), 0)) AS cleanup_pending,
                   (SELECT COUNT(*) FROM report_photos WHERE report_id = reports.id) AS extras
            FROM reports LEFT JOIN report_details ON report_details.report_id = reports.id
        """ + suffix, args)

    def lookup(self, db, report_id):
        row = self.rows(db, "WHERE reports.id = ?", (report_id,)).fetchone()
        if row is None:
            raise FileNotFoundError("Report not found.")
        return row

    @staticmethod
    def public(row):
        base = f"/api/waste/reports/{row['id']}"
        photo = f"{base}/photo"
        return {
            "id": row["id"], "observedAt": row["observed_at"],
            "latitude": row["latitude"], "longitude": row["longitude"],
            "description": row["description"],
            "evidenceStatus": row["disposition"] or row["evidence_status"],
            "cleanupStatus": row["cleanup_status"], "photoUrl": photo,
            "cleanupPending": bool(row["cleanup_pending"] and row["cleanup_status"] != "Cleaned up"),
            "photoUrls": [photo, *(f"{photo}/{index}" for index in range(2, row["extras"] + 2))],
            "duplicateOf": row["duplicate_of"],
        }

    def list(self):
        with closing(self.connect()) as db:
            return [self.public(row) for row in self.rows(db, "ORDER BY observed_at DESC, reports.id")]

    def detail(self, db, row, visitor, reviewer=False):
        result = self.public(row)
        report_id = row["id"]
        result["cleanupReportedByVisitor"] = bool(
            result["cleanupPending"] and visitor is not None and self.removal_by(db, row, visitor)
        )
        result["history"] = [{
            "id": event["id"], "kind": event["kind"], "date": event["occurred_at"],
            "label": OBSERVATIONS.get(event["kind"]) or ACTIONS[event["kind"]],
            "note": event["note"], "undone": bool(event["undone"]),
            "photoUrl": f"/api/waste/reports/{report_id}/history/{event['id']}/photo" if event["has_photo"] else None,
            **({"source": ("Reviewer" if event["kind"] in ACTIONS else
                           "Original reporter" if event["actor"] == row["owner"] else f"Visitor {event['actor'][:8]}")}
               if reviewer else {}),
        } for event in db.execute("""
            SELECT id, occurred_at, actor, kind, note, photo IS NOT NULL AS has_photo, undone
            FROM report_events WHERE report_id = ? ORDER BY id
        """, (report_id,))]
        owns = visitor is not None and row["owner"] == visitor
        result["canManageConsent"] = owns
        if owns or reviewer:
            consent = db.execute("SELECT allowed FROM reuse_consent WHERE report_id = ?", (report_id,)).fetchone()
            result["modelConsent"] = bool(consent and consent["allowed"])
        if reviewer:
            result["category"] = row["category"]
        return result

    def get(self, report_id, visitor=None, reviewer=False):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            row = self.lookup(db, report_id)
            return self.detail(db, row, visitor, reviewer)

    def photo(self, report_id, position=1, event_id=None):
        with closing(self.connect()) as db:
            if event_id is not None:
                query = "SELECT photo FROM report_events WHERE report_id = ? AND id = ?"
                params = (report_id, event_id)
            elif position == 1:
                query = "SELECT photo FROM reports WHERE id = ?"
                params = (report_id,)
            else:
                query = "SELECT photo FROM report_photos WHERE report_id = ? AND position = ?"
                params = (report_id, position)
            row = db.execute(query, params).fetchone()
            if row is None or row["photo"] is None:
                raise FileNotFoundError("Photo not found.")
            return row["photo"]

    def add(self, payload, visitor=None):
        key, description, lat, lon, photos, consent, digest = submission(payload)
        with closing(self.connect()) as db, db:
            original = db.execute("SELECT id, fingerprint FROM reports WHERE request_key = ?", (key,)).fetchone()
            if original is not None:
                return self.retry(db, original, digest), False

            clean = [public_photo(data, mime) for mime, data in photos]
            report_id = uuid4().hex
            created = db.execute("""
                INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?, 'Reported', 'Open', ?)
                ON CONFLICT(request_key) DO NOTHING
            """, (report_id, key, digest, now(), lat, lon, description, clean[0])).rowcount == 1
            if created:
                db.execute("INSERT INTO report_details (report_id, owner) VALUES (?, ?)", (report_id, visitor))
                db.execute("INSERT INTO reuse_consent VALUES (?, ?)", (report_id, consent))
                db.executemany("INSERT INTO report_photos VALUES (?, ?, ?)", (
                    (report_id, position, photo) for position, photo in enumerate(clean[1:], 2)
                ))
            original = db.execute("SELECT id, fingerprint FROM reports WHERE request_key = ?", (key,)).fetchone()
            return self.retry(db, original, digest), created

    def retry(self, db, row, digest):
        if row["fingerprint"] != digest:
            raise SubmissionConflict("This submission key already belongs to another report.")
        return self.public(self.lookup(db, row["id"]))

    @staticmethod
    def removal_by(db, row, visitor):
        return db.execute("""
            SELECT 1 FROM report_events
            WHERE report_id = ? AND kind = 'removed' AND actor = ? AND id > ? LIMIT 1
        """, (row["id"], visitor, row["last_cleanup"])).fetchone() is not None

    def event(self, report_id, payload, visitor, *, reviewer=False, reviewer_view=False):
        payload = object_payload(payload)
        key = request_key(payload)
        kind = payload.get("kind")
        if not isinstance(kind, str) or kind not in (ACTIONS if reviewer else OBSERVATIONS):
            raise InvalidReport("Choose a valid observation or review action.")
        note = short_text(payload.get("note", ""), "a note", required=kind in {"dismiss", "duplicate"})
        target = payload.get("target")
        if kind == "duplicate" and (not isinstance(target, str) or not KEY.fullmatch(target) or target == report_id):
            raise InvalidReport("Enter a different report ID.")
        category = short_text(payload.get("category", ""), "a category", limit=80) if kind == "category" else ""
        photo = None
        photo_digest = None
        if "photo" in payload:
            if reviewer and kind != "clean":
                raise InvalidReport("Attach reviewer photos when marking cleanup.")
            mime, image = photo_input(payload["photo"])
            photo_digest = [mime, sha256(image).hexdigest()]
            photo = public_photo(image, mime)
        actor = "reviewer" if reviewer else visitor
        reviewer_view = reviewer or reviewer_view
        digest = fingerprint([kind, note, target if kind == "duplicate" else None, category, photo_digest, actor])
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = self.lookup(db, report_id)
            previous_event = db.execute(
                "SELECT fingerprint FROM report_events WHERE report_id = ? AND request_key = ?", (report_id, key)
            ).fetchone()
            if previous_event is not None:
                if previous_event["fingerprint"] != digest:
                    raise SubmissionConflict("This key already belongs to another observation or review.")
                return self.detail(db, row, visitor, reviewer_view), False

            if kind == "removed":
                if row["cleanup_status"] == "Cleaned up":
                    raise InvalidReport("Cleanup has already been approved for this report.")
                if self.removal_by(db, row, visitor):
                    return self.detail(db, row, visitor, reviewer_view), False

            previous = self.review(db, row, kind, target, category) if reviewer else None
            db.execute("""
                INSERT INTO report_events
                    (report_id, request_key, fingerprint, occurred_at, actor, kind, note, photo, previous)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (report_id, key, digest, now(), actor, kind, note, photo, previous))
            if kind == "visible" and row["evidence_status"] == "Reported" and self.corroborated(db, row):
                db.execute("UPDATE reports SET evidence_status = 'Corroborated' WHERE id = ?", (report_id,))
            return self.detail(db, self.lookup(db, report_id), visitor, reviewer_view), True

    @staticmethod
    def corroborated(db, row):
        owner = row["owner"]
        distinct = db.execute("""
            SELECT COUNT(DISTINCT actor) FROM report_events WHERE report_id = ? AND kind = 'visible'
                AND (? IS NULL OR actor != ?)
        """, (row["id"], owner, owner)).fetchone()[0]
        # A legacy report has no browser identity. Require two distinct follow-up sources.
        return distinct >= (1 if owner else 2)

    def review(self, db, row, kind, target, category):
        report_id = row["id"]
        state = {field: row[field] for field in STATE_FIELDS}
        previous = json.dumps(state)
        if kind == "verify":
            state.update(evidence_status="Verified", disposition=None, duplicate_of=None)
        elif kind == "dismiss":
            state.update(disposition="Dismissed", duplicate_of=None)
        elif kind == "duplicate":
            related = self.rows(db, "WHERE reports.id = ?", (target,)).fetchone()
            if related is None or related["disposition"]:
                raise InvalidReport("Choose an existing active or resolved report as the duplicate target.")
            if db.execute("SELECT 1 FROM report_details WHERE duplicate_of = ?", (report_id,)).fetchone():
                raise InvalidReport("This report already has linked duplicates. Restore their links first.")
            state.update(disposition="Duplicate", duplicate_of=target)
        elif kind == "restore":
            state.update(disposition=None, duplicate_of=None)
        elif kind == "plan":
            state["cleanup_status"] = "Planned"
        elif kind == "clean":
            state["cleanup_status"] = "Cleaned up"
        elif kind == "reopen":
            state["cleanup_status"] = "Open"
        elif kind == "category":
            state["category"] = category
        else:
            last = db.execute("""
                SELECT id, previous FROM report_events
                WHERE report_id = ? AND previous IS NOT NULL AND undone = 0 ORDER BY id DESC LIMIT 1
            """, (report_id,)).fetchone()
            if last is None:
                raise InvalidReport("There is no review decision to undo.")
            before = json.loads(last["previous"])
            if before["evidence_status"] == "Reported" and self.corroborated(db, row):
                before["evidence_status"] = "Corroborated"
            if before["duplicate_of"]:
                related = self.lookup(db, before["duplicate_of"])
                if related["disposition"] or db.execute(
                    "SELECT 1 FROM report_details WHERE duplicate_of = ?", (report_id,)
                ).fetchone():
                    raise InvalidReport("The former duplicate link is no longer valid.")
            state = before
            db.execute("UPDATE report_events SET undone = 1 WHERE id = ?", (last["id"],))
            previous = None
        db.execute("""
            UPDATE reports SET evidence_status = :evidence_status, cleanup_status = :cleanup_status WHERE id = :id
        """, {**state, "id": report_id})
        db.execute("""
            INSERT INTO report_details (report_id, disposition, duplicate_of, category) VALUES (?, ?, ?, ?)
            ON CONFLICT(report_id) DO UPDATE SET
                disposition = excluded.disposition, duplicate_of = excluded.duplicate_of, category = excluded.category
        """, (report_id, state["disposition"], state["duplicate_of"], state["category"]))
        return previous

    def withdraw(self, report_id, visitor, reviewer=False):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = self.lookup(db, report_id)
            if visitor is None or row["owner"] != visitor:
                raise PermissionError("Only the original reporter can withdraw permission.")
            db.execute("UPDATE reuse_consent SET allowed = 0 WHERE report_id = ?", (report_id,))
            return self.detail(db, row, visitor, reviewer)

    def export(self, report_id=None):
        output = BytesIO()
        with closing(self.connect()) as db, db, ZipFile(output, "w") as archive:
            db.execute("BEGIN")
            if report_id is None:
                rows = self.rows(db, """
                    WHERE evidence_status = 'Verified' AND disposition IS NULL AND category != ''
                    AND EXISTS (SELECT 1 FROM reuse_consent WHERE report_id = reports.id AND allowed = 1)
                    ORDER BY reports.id
                """)
            else:
                rows = [self.lookup(db, report_id)]
            manifest = []
            for row in rows:
                item = self.public(row)
                prefix = row["id"]
                files = [f"{prefix}/photo-1.jpg"]
                archive.writestr(files[0], db.execute("SELECT photo FROM reports WHERE id = ?", (prefix,)).fetchone()[0])
                for photo in db.execute("SELECT position, photo FROM report_photos WHERE report_id = ? ORDER BY position", (prefix,)):
                    files.append(f"{prefix}/photo-{photo['position']}.jpg")
                    archive.writestr(files[-1], photo["photo"])
                item["files"] = files
                if report_id is None:
                    item["category"] = row["category"]
                else:
                    item["history"] = self.detail(db, row, None)["history"]
                    for photo in db.execute("SELECT id, photo FROM report_events WHERE report_id = ? AND photo IS NOT NULL", (prefix,)):
                        name = f"{prefix}/observation-{photo['id']}.jpg"
                        archive.writestr(name, photo["photo"])
                        next(event for event in item["history"] if event["id"] == photo["id"])["file"] = name
                manifest.append(item)
            archive.writestr("manifest.json", json.dumps(manifest, indent=2))
        return output.getvalue()
