"""Separate SQLite-backed store for collected regulatory documents."""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime, timezone
import difflib, hashlib, json, mimetypes, re, sqlite3, uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SCHEMA_VERSION = 1
DOCUMENT_STATUSES = frozenset({"discovered", "pending_review", "verified", "in_force", "repealed", "attention_required"})
MAX_ORIGINAL_BYTES = 50 * 1024 * 1024

def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def _filename(value: str) -> str:
    return (re.sub(r"[^A-Za-z0-9._-]+", "_", Path(value).name.strip()).strip("._") or "document.bin")[:180]

class RegulatoryRepository:
    """Collected items are immutable by version and always enter pending_review."""
    def __init__(self, root: str | Path):
        requested_root = Path(root).expanduser()
        if requested_root.is_symlink():
            raise ValueError("Regulatory storage root must not be a symlink.")
        self.root = requested_root.resolve()
        self.originals = self.root / "originals"
        self.root.mkdir(parents=True, exist_ok=True)
        self.originals.mkdir(parents=True, exist_ok=True)
        if self.root.is_symlink() or self.originals.is_symlink():
            raise ValueError("Symlink storage is not allowed.")
        self.database_path = self.root / "regulatory.sqlite3"
        self._initialize()

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.database_path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=15000")
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        else:
            db.commit()
        finally:
            db.close()

    def _initialize(self):
        with self._db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
            CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sources(
              source_id TEXT PRIMARY KEY,name TEXT NOT NULL,base_url TEXT NOT NULL UNIQUE,
              source_type TEXT NOT NULL,enabled INTEGER NOT NULL,check_interval_seconds INTEGER NOT NULL,
              last_checked_at TEXT,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS documents(
              document_id TEXT PRIMARY KEY,source_id TEXT NOT NULL REFERENCES sources(source_id),
              external_id TEXT NOT NULL,title TEXT NOT NULL,document_type TEXT NOT NULL,issuer TEXT NOT NULL,
              document_number TEXT NOT NULL,issued_at TEXT,effective_from TEXT,effective_to TEXT,
              status TEXT NOT NULL,source_url TEXT NOT NULL,current_version_id TEXT,
              created_at TEXT NOT NULL,updated_at TEXT NOT NULL,UNIQUE(source_id,external_id));
            CREATE TABLE IF NOT EXISTS versions(
              version_id TEXT PRIMARY KEY,document_id TEXT NOT NULL REFERENCES documents(document_id),
              version_number INTEGER NOT NULL,content_hash TEXT NOT NULL,original_filename TEXT NOT NULL,
              media_type TEXT NOT NULL,storage_path TEXT NOT NULL,extracted_text TEXT NOT NULL,
              fetched_at TEXT NOT NULL,UNIQUE(document_id,version_number),UNIQUE(document_id,content_hash));
            CREATE TABLE IF NOT EXISTS audit_log(
              event_id TEXT PRIMARY KEY,entity_type TEXT NOT NULL,entity_id TEXT NOT NULL,
              action TEXT NOT NULL,details_json TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_docs_status ON documents(status,updated_at);
            CREATE INDEX IF NOT EXISTS idx_versions_doc ON versions(document_id,version_number DESC);
            CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log(entity_type,entity_id,created_at);
            """)
            row = db.execute("SELECT value FROM metadata WHERE key='schema_version'").fetchone()
            if row is None:
                db.execute("INSERT INTO metadata VALUES('schema_version',?)", (str(SCHEMA_VERSION),))
            elif int(row["value"]) != SCHEMA_VERSION:
                raise RuntimeError("Unsupported regulatory database schema version.")

    @staticmethod
    def _url(value: str) -> str:
        value = str(value).strip()
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("URL must be absolute HTTP(S), without embedded credentials.")
        return value

    @staticmethod
    def _audit(db, kind, entity_id, action, details=None):
        db.execute("INSERT INTO audit_log VALUES(?,?,?,?,?,?)",
          (uuid.uuid4().hex,kind,entity_id,action,json.dumps(details or {},ensure_ascii=False,sort_keys=True),_now()))

    def add_source(self, name: str, base_url: str, *, source_type="official",
                   check_interval_seconds=86400, enabled=True) -> dict[str, Any]:
        name, url = str(name).strip(), self._url(base_url)
        interval = int(check_interval_seconds)
        if not name or len(name)>200: raise ValueError("Source name must contain 1-200 characters.")
        if not 300<=interval<=31536000: raise ValueError("Interval must be 5 minutes to 365 days.")
        if source_type not in {"official","operator","technical","other"}: raise ValueError("Invalid source type.")
        sid, now = uuid.uuid4().hex, _now()
        with self._db() as db:
            if db.execute("SELECT 1 FROM sources WHERE base_url=?",(url,)).fetchone():
                raise ValueError("Source URL already registered.")
            db.execute("INSERT INTO sources VALUES(?,?,?,?,?,?,?,?,?)",
              (sid,name,url,source_type,int(bool(enabled)),interval,None,now,now))
            self._audit(db,"source",sid,"source_registered",{"name":name,"url":url})
        return self.get_source(sid)

    def get_source(self, source_id):
        with self._db() as db: row=db.execute("SELECT * FROM sources WHERE source_id=?",(source_id,)).fetchone()
        if row is None: raise KeyError(source_id)
        return dict(row)

    def list_sources(self, *, enabled_only=False):
        sql="SELECT * FROM sources"+(" WHERE enabled=1" if enabled_only else "")+" ORDER BY name COLLATE NOCASE"
        with self._db() as db: return [dict(r) for r in db.execute(sql)]

    def mark_source_checked(self, source_id):
        now=_now()
        with self._db() as db:
            cur=db.execute("UPDATE sources SET last_checked_at=?,updated_at=? WHERE source_id=?",(now,now,source_id))
            if cur.rowcount!=1: raise KeyError(source_id)
            self._audit(db,"source",source_id,"source_checked")

    def save_document(self, *, source_id, title, source_url, original: bytes, original_filename,
                      external_id=None, document_type="other", issuer="", document_number="",
                      issued_at=None, effective_from=None, effective_to=None, extracted_text="",
                      media_type=None):
        title,url=str(title).strip(),self._url(source_url)
        if not title or len(title)>1000: raise ValueError("Title must contain 1-1000 characters.")
        if not isinstance(original,bytes) or not original: raise ValueError("Original must be non-empty bytes.")
        if len(original)>MAX_ORIGINAL_BYTES: raise ValueError("Original exceeds 50 MiB.")
        types={"law","order","decree","letter","extract","edo_format","xsd","xml_example","guidance","other"}
        if document_type not in types: raise ValueError("Unsupported document type.")
        external_id=(str(external_id).strip() if external_id else "") or url
        digest=hashlib.sha256(original).hexdigest()
        filename=_filename(original_filename)
        media_type=media_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
        relative=Path("originals")/digest[:2]/(digest+"_"+filename)
        target=self.root/relative
        if not target.resolve().is_relative_to(self.originals): raise ValueError("Unsafe original path.")
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.parent.is_symlink() or target.is_symlink(): raise ValueError("Symlink in original storage.")
        created=False
        if not target.exists():
            temp=target.with_name("."+target.name+"."+uuid.uuid4().hex+".tmp")
            try:
                with temp.open("xb") as stream: stream.write(original); stream.flush()
                temp.replace(target); created=True
            finally: temp.unlink(missing_ok=True)
        did,vid,now=uuid.uuid4().hex,uuid.uuid4().hex,_now()
        try:
            with self._db() as db:
                if not db.execute("SELECT 1 FROM sources WHERE source_id=?",(source_id,)).fetchone():
                    raise KeyError(source_id)
                row=db.execute("SELECT document_id FROM documents WHERE source_id=? AND external_id=?",
                               (source_id,external_id)).fetchone()
                duplicate=False
                if row is None:
                    db.execute("""INSERT INTO documents(document_id,source_id,external_id,title,document_type,
                      issuer,document_number,issued_at,effective_from,effective_to,status,source_url,created_at,updated_at)
                      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (did,source_id,external_id,title,document_type,issuer,document_number,issued_at,
                       effective_from,effective_to,"pending_review",url,now,now))
                    number=1
                    self._audit(db,"document",did,"document_discovered",{"title":title,"source_url":url})
                else:
                    did=row["document_id"]
                    duplicate=bool(db.execute("SELECT 1 FROM versions WHERE document_id=? AND content_hash=?",
                                              (did,digest)).fetchone())
                    if duplicate:
                        db.execute("UPDATE documents SET title=?,source_url=?,updated_at=? WHERE document_id=?",
                                   (title,url,now,did))
                    else:
                        number=db.execute("SELECT COALESCE(MAX(version_number),0)+1 FROM versions WHERE document_id=?",
                                          (did,)).fetchone()[0]
                        db.execute("""UPDATE documents SET title=?,document_type=?,issuer=?,document_number=?,
                          issued_at=?,effective_from=?,effective_to=?,status='pending_review',source_url=?,updated_at=?
                          WHERE document_id=?""",
                          (title,document_type,issuer,document_number,issued_at,effective_from,effective_to,url,now,did))
                if not duplicate:
                    db.execute("INSERT INTO versions VALUES(?,?,?,?,?,?,?,?,?)",
                      (vid,did,number,digest,filename,media_type,relative.as_posix(),extracted_text,now))
                    db.execute("UPDATE documents SET current_version_id=? WHERE document_id=?",(vid,did))
                    self._audit(db,"document",did,"version_collected",{"version":number,"sha256":digest})
        except Exception:
            if created:
                try: target.unlink(missing_ok=True)
                except OSError: pass
            raise
        return self.get_document(did)

    def get_document(self, document_id):
        with self._db() as db:
            row=db.execute("""SELECT d.*,v.version_number,v.content_hash,v.original_filename,
              v.media_type,v.storage_path,v.fetched_at FROM documents d LEFT JOIN versions v
              ON v.version_id=d.current_version_id WHERE d.document_id=?""",(document_id,)).fetchone()
        if row is None: raise KeyError(document_id)
        return dict(row)

    def list_documents(self, *, status=None, source_id=None, limit=200):
        limit=max(1,min(int(limit),1000)); clauses=[]; values=[]
        if status is not None:
            if status not in DOCUMENT_STATUSES: raise ValueError("Invalid document status.")
            clauses.append("d.status=?"); values.append(status)
        if source_id is not None: clauses.append("d.source_id=?"); values.append(source_id)
        sql="""SELECT d.*,v.version_number,v.content_hash,v.original_filename,v.media_type,v.fetched_at
          FROM documents d LEFT JOIN versions v ON v.version_id=d.current_version_id"""
        if clauses: sql+=" WHERE "+" AND ".join(clauses)
        sql+=" ORDER BY d.updated_at DESC LIMIT ?"; values.append(limit)
        with self._db() as db: return [dict(r) for r in db.execute(sql,values)]

    def get_document_content(self, document_id):
        """Return the current extracted text together with document metadata."""
        with self._db() as db:
            row = db.execute("""SELECT d.*,v.version_number,v.content_hash,v.original_filename,
                v.media_type,v.storage_path,v.extracted_text,v.fetched_at
                FROM documents d LEFT JOIN versions v ON v.version_id=d.current_version_id
                WHERE d.document_id=?""", (document_id,)).fetchone()
        if row is None:
            raise KeyError(document_id)
        return dict(row)

    def list_versions(self, document_id):
        with self._db() as db:
            if not db.execute("SELECT 1 FROM documents WHERE document_id=?",(document_id,)).fetchone():
                raise KeyError(document_id)
            return [dict(r) for r in db.execute("SELECT * FROM versions WHERE document_id=? ORDER BY version_number",
                                                (document_id,))]

    def compare_versions(self, document_id, *, max_diff_chars=16000):
        """Compare adjacent extracted-text versions; never infer legal effect."""
        versions = self.list_versions(document_id)
        comparisons = []
        for previous, current in zip(versions, versions[1:]):
            old_lines = (previous.get("extracted_text") or "").splitlines()
            new_lines = (current.get("extracted_text") or "").splitlines()
            diff_lines = list(difflib.unified_diff(old_lines, new_lines, fromfile=f"Version {previous['version_number']}", tofile=f"Version {current['version_number']}", lineterm=""))
            diff_text = "\n".join(diff_lines)
            truncated = len(diff_text) > max_diff_chars
            if truncated:
                diff_text = diff_text[:max_diff_chars] + "\n… diff truncated; originals are preserved."
            comparisons.append({"from_version": previous["version_number"], "to_version": current["version_number"], "from_fetched_at": previous["fetched_at"], "to_fetched_at": current["fetched_at"], "added_lines": sum(1 for line in diff_lines if line.startswith("+") and not line.startswith("+++")), "removed_lines": sum(1 for line in diff_lines if line.startswith("-") and not line.startswith("---")), "changed": previous["content_hash"] != current["content_hash"], "truncated": truncated, "diff": diff_text})
        return comparisons

    def read_original(self, document_id, version_number=None):
        with self._db() as db:
            if version_number is None:
                row=db.execute("""SELECT v.storage_path FROM versions v JOIN documents d
                  ON d.current_version_id=v.version_id WHERE d.document_id=?""",(document_id,)).fetchone()
            else:
                row=db.execute("SELECT storage_path FROM versions WHERE document_id=? AND version_number=?",
                               (document_id,int(version_number))).fetchone()
        if row is None: raise KeyError(document_id)
        candidate=self.root/row["storage_path"]
        if candidate.is_symlink():
            raise ValueError("Stored original must not be a symlink.")
        path=candidate.resolve()
        if not path.is_relative_to(self.originals) or path.is_symlink():
            raise ValueError("Original path escapes storage.")
        return path.read_bytes()

    def set_document_status(self, document_id, status, *, reviewer, note=""):
        if status not in DOCUMENT_STATUSES: raise ValueError("Unsupported status.")
        reviewer=str(reviewer).strip()
        if not reviewer or len(reviewer)>200 or len(note)>4000:
            raise ValueError("Reviewer required; note limit is 4000 characters.")
        now=_now()
        with self._db() as db:
            cur=db.execute("UPDATE documents SET status=?,updated_at=? WHERE document_id=?",
                           (status,now,document_id))
            if cur.rowcount!=1: raise KeyError(document_id)
            self._audit(db,"document",document_id,"status_changed",
                        {"status":status,"reviewer":reviewer,"note":note})
        return self.get_document(document_id)

    def audit_events(self, *, entity_type=None, entity_id=None, limit=200):
        limit=max(1,min(int(limit),1000)); clauses=[]; values=[]
        if entity_type is not None: clauses.append("entity_type=?"); values.append(entity_type)
        if entity_id is not None: clauses.append("entity_id=?"); values.append(entity_id)
        sql="SELECT * FROM audit_log"
        if clauses: sql+=" WHERE "+" AND ".join(clauses)
        sql+=" ORDER BY created_at DESC LIMIT ?"; values.append(limit)
        with self._db() as db: rows=db.execute(sql,values).fetchall()
        return [{**dict(r),"details":json.loads(r["details_json"])} for r in rows]
