"""Opt-in periodic monitoring for operator-configured regulatory feeds."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import sqlite3
import threading
import time
import uuid

from backend.regulatory_collector import CollectionError, collect_url, discover_publications
from backend.regulatory_repository import RegulatoryRepository

logger = logging.getLogger("local_assistant.regulatory_monitor")


class RegulatoryMonitor:
    def __init__(self, repository: RegulatoryRepository):
        self.repository = repository
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS monitor_config(
              source_id TEXT PRIMARY KEY, feed_url TEXT NOT NULL,
              interval_seconds INTEGER NOT NULL, enabled INTEGER NOT NULL,
              updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS monitor_seen(
              source_id TEXT NOT NULL, url TEXT NOT NULL, first_seen_at TEXT NOT NULL,
              document_id TEXT, title TEXT NOT NULL DEFAULT '',
              PRIMARY KEY(source_id,url));
            CREATE TABLE IF NOT EXISTS monitor_events(
              event_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, url TEXT NOT NULL,
              title TEXT NOT NULL, status TEXT NOT NULL, document_id TEXT,
              message TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_monitor_events_date ON monitor_events(created_at DESC);
            """)

    def _db(self):
        db = sqlite3.connect(self.repository.database_path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        return _Connection(db)

    def configure(self, source_id: str, feed_url: str, interval_seconds: int, enabled: bool = True):
        source = self.repository.get_source(source_id)
        if not source["enabled"] and enabled:
            raise ValueError("Сначала включите сам источник.")
        if not isinstance(feed_url, str) or not feed_url.startswith("https://") or len(feed_url) > 2048:
            raise ValueError("Укажите HTTPS-адрес RSS/Atom или sitemap.")
        if isinstance(interval_seconds, bool) or not isinstance(interval_seconds, int) or not 900 <= interval_seconds <= 31536000:
            raise ValueError("Интервал должен быть от 15 минут до 365 дней.")
        # Validate host and public DNS before persisting a schedule.
        from backend.regulatory_collector import _validate_target
        import urllib.parse
        host = urllib.parse.urlsplit(source["base_url"]).hostname
        _validate_target(feed_url, host)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._db() as db:
            db.execute("""INSERT INTO monitor_config VALUES(?,?,?,?,?)
              ON CONFLICT(source_id) DO UPDATE SET feed_url=excluded.feed_url,
              interval_seconds=excluded.interval_seconds,enabled=excluded.enabled,updated_at=excluded.updated_at""",
              (source_id, feed_url, interval_seconds, int(bool(enabled)), now))
        self._event(source_id, feed_url, "Настройки мониторинга сохранены.", "configured")
        return self.get_config(source_id)

    def get_config(self, source_id: str):
        with self._db() as db:
            row = db.execute("SELECT * FROM monitor_config WHERE source_id=?", (source_id,)).fetchone()
        return dict(row) if row else None

    def list_configs(self):
        with self._db() as db:
            rows = db.execute("""SELECT c.*,s.name AS source_name,s.enabled AS source_enabled,
              s.last_checked_at FROM monitor_config c JOIN sources s ON s.source_id=c.source_id
              ORDER BY s.name COLLATE NOCASE""").fetchall()
        return [dict(row) for row in rows]

    def events(self, limit=100):
        with self._db() as db:
            rows = db.execute("SELECT * FROM monitor_events ORDER BY created_at DESC LIMIT ?", (max(1,min(int(limit),300)),)).fetchall()
        return [dict(row) for row in rows]

    def _event(self, source_id, url, message, status, document_id=None, title=""):
        with self._db() as db:
            db.execute("INSERT INTO monitor_events VALUES(?,?,?,?,?,?,?,?)",
              (uuid.uuid4().hex, source_id, url, title, status, document_id, message,
               datetime.now(timezone.utc).isoformat(timespec="seconds")))

    def run_once(self, source_id: str | None = None):
        configs = [c for c in self.list_configs() if c["enabled"] and c["source_enabled"]
                   and (source_id is None or c["source_id"] == source_id)]
        result = {"sources_checked": 0, "new_documents": 0, "errors": []}
        now = time.time()
        for config in configs:
            try:
                last = config.get("last_checked_at")
                if source_id is None and last:
                    try:
                        elapsed = now - datetime.fromisoformat(last).timestamp()
                        if elapsed < config["interval_seconds"]:
                            continue
                    except (ValueError, TypeError):
                        pass
                candidates = discover_publications(self.repository, config["source_id"], config["feed_url"], limit=200)
                result["sources_checked"] += 1
                for candidate in candidates:
                    url = candidate["url"]
                    with self._db() as db:
                        inserted = db.execute("INSERT OR IGNORE INTO monitor_seen(source_id,url,first_seen_at,title) VALUES(?,?,?,?)",
                          (config["source_id"], url, datetime.now(timezone.utc).isoformat(timespec="seconds"), candidate.get("title", ""))).rowcount
                    if not inserted:
                        continue
                    try:
                        document = collect_url(self.repository, config["source_id"], url)
                        with self._db() as db:
                            db.execute("UPDATE monitor_seen SET document_id=? WHERE source_id=? AND url=?",
                              (document["document_id"], config["source_id"], url))
                        self._event(config["source_id"], url, "Новая публикация сохранена и ожидает проверки оператора.", "pending_review", document["document_id"], candidate.get("title", ""))
                        result["new_documents"] += 1
                    except Exception as error:
                        self._event(config["source_id"], url, f"Не удалось загрузить публикацию: {error}", "error", title=candidate.get("title", ""))
                        result["errors"].append({"source_id": config["source_id"], "url": url, "error": str(error)})
                self.repository.mark_source_checked(config["source_id"])
            except Exception as error:
                logger.exception("Regulatory source monitoring failed: %s", config["source_id"])
                self._event(config["source_id"], config["feed_url"], f"Ошибка проверки источника: {error}", "error")
                result["errors"].append({"source_id": config["source_id"], "error": str(error)})
        return result

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="regulatory-monitor", daemon=True)
        self._thread.start()

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception:
                logger.exception("Unexpected regulatory monitor loop error")
            self._stop.wait(60)

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)


class _Connection:
    def __init__(self, db): self.db = db
    def __enter__(self): return self.db
    def __exit__(self, typ, value, tb):
        try:
            if typ: self.db.rollback()
            else: self.db.commit()
        finally: self.db.close()
        return False
