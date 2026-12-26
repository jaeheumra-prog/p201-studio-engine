"""SQLite documents with compare-and-swap revisions and managed media files."""

from __future__ import annotations

import json
import mimetypes
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import RLock

from .models import ProjectSpec, now, uid


class ConflictError(Exception):
    pass


class Store:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.media_dir = self.root / "media"
        self.exports_dir = self.root / "exports"
        for path in [self.root, self.media_dir, self.exports_dir]:
            path.mkdir(parents=True, exist_ok=True)
        self.db = self.root / "studio.sqlite3"
        self.lock = RLock()
        with self.connection() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY, revision INTEGER NOT NULL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS revisions (
                    project_id TEXT, revision INTEGER, data TEXT NOT NULL, created_at TEXT,
                    PRIMARY KEY(project_id, revision));
                CREATE TABLE IF NOT EXISTS media (
                    id TEXT PRIMARY KEY, filename TEXT, stored_name TEXT, mime TEXT,
                    size INTEGER, created_at TEXT);
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.db, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def list_projects(self):
        with self.connection() as db:
            rows = db.execute("SELECT data FROM projects ORDER BY rowid DESC").fetchall()
        return [
            {
                "project_id": p["project_id"],
                "title": p["title"],
                "logline": p["logline"],
                "revision": p["revision"],
                "shot_count": len(p["shots"]),
                "updated_at": p["updated_at"],
            }
            for p in (json.loads(row[0]) for row in rows)
        ]

    def get(self, project_id: str) -> ProjectSpec:
        with self.connection() as db:
            row = db.execute("SELECT data FROM projects WHERE id=?", (project_id,)).fetchone()
        if not row:
            raise KeyError("Project not found")
        return ProjectSpec.model_validate_json(row[0])

    def save(self, project: ProjectSpec, *, create=False) -> ProjectSpec:
        # Re-validation catches invalid relationships after mutations of nested lists.
        project = ProjectSpec.model_validate(project.model_dump())
        with self.lock, self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT revision FROM projects WHERE id=?", (project.project_id,)).fetchone()
            if create and old:
                raise ConflictError("Project ID already exists")
            if not create and not old:
                raise KeyError("Project not found")
            if old and old[0] != project.revision:
                raise ConflictError("Project changed. Reload and retry; your changes were not saved.")
            project.revision = (old[0] if old else 0) + 1
            project.updated_at = now()
            data = project.model_dump_json()
            db.execute(
                "INSERT OR REPLACE INTO projects VALUES (?,?,?)", (project.project_id, project.revision, data)
            )
            db.execute(
                "INSERT INTO revisions VALUES (?,?,?,?)",
                (project.project_id, project.revision, data, project.updated_at),
            )
        return project

    def revisions(self, project_id):
        with self.connection() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT revision,created_at FROM revisions WHERE project_id=? ORDER BY revision DESC",
                    (project_id,),
                )
            ]

    def restore(self, project_id, revision):
        with self.lock:
            current = self.get(project_id)
            with self.connection() as db:
                row = db.execute(
                    "SELECT data FROM revisions WHERE project_id=? AND revision=?", (project_id, revision)
                ).fetchone()
            if not row:
                raise KeyError("Revision not found")
            old = ProjectSpec.model_validate_json(row[0])
            old.revision = current.revision
            return self.save(old)

    def add_media(self, filename: str, content: bytes, mime: str | None = None):
        media_id = uid("MEDIA")
        filename = Path(filename.replace("\\", "/")).name[:200] or "upload.bin"
        ext = Path(filename).suffix.lower()
        # Do not serve active document formats from the application's origin.
        allowed = {
            ".png",
            ".jpg",
            ".jpeg",
            ".webp",
            ".gif",
            ".mp4",
            ".mov",
            ".webm",
            ".mkv",
            ".wav",
            ".mp3",
            ".ogg",
            ".flac",
            ".m4a",
            ".aac",
            ".glb",
            ".blend",
            ".exr",
            ".json",
        }
        if ext not in allowed:
            raise ValueError("Unsupported media extension")
        stored = media_id + ext
        path = self.media_dir / stored
        path.write_bytes(content)
        mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        try:
            with self.connection() as db:
                db.execute(
                    "INSERT INTO media VALUES (?,?,?,?,?,?)",
                    (media_id, filename, stored, mime, len(content), now()),
                )
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return self.media(media_id)

    def media(self, media_id: str):
        with self.connection() as db:
            row = db.execute("SELECT * FROM media WHERE id=?", (media_id,)).fetchone()
        if not row:
            raise KeyError("Media not found")
        return dict(row)

    def media_path(self, media_id: str) -> Path:
        return self.media_dir / self.media(media_id)["stored_name"]

    def setting(self, key, default=None):
        with self.connection() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        with self.connection() as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))

    def exports(self, project_id=None):
        with self.connection() as db:
            rows = db.execute(
                "SELECT key,value FROM settings WHERE substr(key,1,7)='EXPORT_' ORDER BY rowid DESC LIMIT 200"
            ).fetchall()
        items = [{"export_id": row[0], **json.loads(row[1])} for row in rows]
        return [item for item in items if not project_id or item.get("project_id") == project_id]
