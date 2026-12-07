"""watch.db 统一连接/Schema 入口: collector 与 web/api 共用。"""
import sqlite3
import threading

from ..config import DATA

DB = DATA / "watch.db"
_schema_ready_path = set()
_schema_lock = threading.Lock()


def _db_key():
    return str(DB.resolve())


def _add_column(c, sql):
    try:
        c.execute(sql)
    except sqlite3.OperationalError as e:
        if "duplicate column name" not in str(e).lower():
            raise


def ensure_schema(c):
    """权威 DDL: 所有表/列迁移只在这里维护, 每进程每库路径跑一次。"""
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA busy_timeout=5000")
    key = _db_key()
    if key in _schema_ready_path:
        return
    with _schema_lock:
        if key in _schema_ready_path:
            return
        c.execute("""CREATE TABLE IF NOT EXISTS seen(
            k TEXT PRIMARY KEY, first_seen TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS jobs(
            k TEXT PRIMARY KEY, source TEXT, company TEXT, title TEXT, url TEXT,
            location TEXT, salary TEXT, publish_time TEXT, description TEXT,
            track TEXT DEFAULT '', status TEXT DEFAULT '', contact TEXT DEFAULT '',
            first_seen TEXT)""")
        jcols = [r[1] for r in c.execute("PRAGMA table_info(jobs)")]
        if "track" not in jcols:
            _add_column(c, "ALTER TABLE jobs ADD COLUMN track TEXT DEFAULT ''")
            c.execute("UPDATE jobs SET track='agent' WHERE track='' OR track IS NULL")
        if "status" not in jcols:
            _add_column(c, "ALTER TABLE jobs ADD COLUMN status TEXT DEFAULT ''")
        if "contact" not in jcols:
            _add_column(c, "ALTER TABLE jobs ADD COLUMN contact TEXT DEFAULT ''")
        c.execute("""CREATE TABLE IF NOT EXISTS fav(
            k TEXT PRIMARY KEY, fav INTEGER DEFAULT 0, note TEXT DEFAULT '', updated_at TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS meta(
            k TEXT PRIMARY KEY, v TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS source_runs(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, source TEXT,
            fetched INT, matched INT, new INT, errors TEXT)""")
        _ensure_tracking_schema(c)
        c.commit()
        _schema_ready_path.add(key)


def _ensure_tracking_schema(c):
    """JD 跟踪 7 表: 进度/事件/邮件/日程/模拟题/产物/AI 运行。幂等。"""
    c.execute("""CREATE TABLE IF NOT EXISTS job_tracking(
        k TEXT PRIMARY KEY, tracked INTEGER DEFAULT 1,
        round_label TEXT DEFAULT '', priority INTEGER DEFAULT 2,
        applied_at TEXT DEFAULT '', channel TEXT DEFAULT '',
        hr_name TEXT DEFAULT '', hr_contact TEXT DEFAULT '',
        expected_salary TEXT DEFAULT '', offered_salary TEXT DEFAULT '',
        out_dir TEXT DEFAULT '', track_slug TEXT DEFAULT '',
        next_action TEXT DEFAULT '', next_action_at TEXT DEFAULT '',
        summary TEXT DEFAULT '',
        created_at TEXT DEFAULT '', updated_at TEXT DEFAULT '')""")
    c.execute("""CREATE TABLE IF NOT EXISTS job_events(
        id INTEGER PRIMARY KEY AUTOINCREMENT, job_k TEXT NOT NULL,
        event_type TEXT DEFAULT 'note', title TEXT DEFAULT '',
        body TEXT DEFAULT '', event_at TEXT DEFAULT '',
        created_at TEXT DEFAULT '')""")
    c.execute("""CREATE INDEX IF NOT EXISTS idx_job_events_k
        ON job_events(job_k, event_at DESC, id DESC)""")
    c.execute("""CREATE TABLE IF NOT EXISTS job_emails(
        id INTEGER PRIMARY KEY AUTOINCREMENT, job_k TEXT NOT NULL,
        direction TEXT DEFAULT 'outbound', sent_at TEXT DEFAULT '',
        sender TEXT DEFAULT '', recipient TEXT DEFAULT '',
        subject TEXT DEFAULT '', summary TEXT DEFAULT '',
        body TEXT DEFAULT '', attachments TEXT DEFAULT '',
        source_file TEXT DEFAULT '',
        created_at TEXT DEFAULT '', updated_at TEXT DEFAULT '')""")
    c.execute("""CREATE INDEX IF NOT EXISTS idx_job_emails_k
        ON job_emails(job_k, sent_at DESC, id DESC)""")
    c.execute("""CREATE TABLE IF NOT EXISTS job_schedules(
        id INTEGER PRIMARY KEY AUTOINCREMENT, job_k TEXT NOT NULL,
        kind TEXT DEFAULT 'interview', title TEXT NOT NULL,
        start_at TEXT NOT NULL, end_at TEXT DEFAULT '',
        timezone TEXT DEFAULT 'Asia/Shanghai',
        location_or_link TEXT DEFAULT '', interviewer TEXT DEFAULT '',
        status TEXT DEFAULT 'upcoming', prep_note TEXT DEFAULT '',
        feedback TEXT DEFAULT '',
        created_at TEXT DEFAULT '', updated_at TEXT DEFAULT '')""")
    c.execute("""CREATE INDEX IF NOT EXISTS idx_job_schedules_k
        ON job_schedules(job_k, start_at DESC, id DESC)""")
    c.execute("""CREATE INDEX IF NOT EXISTS idx_job_schedules_time
        ON job_schedules(start_at)""")
    c.execute("""CREATE TABLE IF NOT EXISTS job_mock_questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT, job_k TEXT NOT NULL,
        category TEXT DEFAULT 'technical', difficulty TEXT DEFAULT 'M',
        question TEXT NOT NULL, intent TEXT DEFAULT '',
        reference_answer TEXT DEFAULT '', follow_ups TEXT DEFAULT '[]',
        my_answer TEXT DEFAULT '', mastery TEXT DEFAULT 'unseen',
        source TEXT DEFAULT 'ai',
        created_at TEXT DEFAULT '', updated_at TEXT DEFAULT '')""")
    c.execute("""CREATE INDEX IF NOT EXISTS idx_job_mock_k
        ON job_mock_questions(job_k, id DESC)""")
    c.execute("""CREATE TABLE IF NOT EXISTS job_artifacts(
        id INTEGER PRIMARY KEY AUTOINCREMENT, job_k TEXT NOT NULL,
        kind TEXT NOT NULL, title TEXT DEFAULT '', summary TEXT DEFAULT '',
        content_md TEXT DEFAULT '', meta_json TEXT DEFAULT '{}',
        file_path TEXT DEFAULT '', learn_url TEXT DEFAULT '',
        created_at TEXT DEFAULT '', updated_at TEXT DEFAULT '')""")
    c.execute("""CREATE INDEX IF NOT EXISTS idx_job_artifacts_k
        ON job_artifacts(job_k, id DESC)""")
    c.execute("""CREATE TABLE IF NOT EXISTS job_ai_runs(
        id TEXT PRIMARY KEY, job_k TEXT NOT NULL, task_kind TEXT NOT NULL,
        engine TEXT DEFAULT 'devin', model TEXT DEFAULT '',
        status TEXT DEFAULT 'running', prompt_preview TEXT DEFAULT '',
        recent_steps TEXT DEFAULT '[]', raw_output TEXT DEFAULT '',
        result_summary TEXT DEFAULT '', error TEXT DEFAULT '',
        started_at TEXT DEFAULT '', finished_at TEXT DEFAULT '')""")
    c.execute("""CREATE INDEX IF NOT EXISTS idx_job_ai_runs_k
        ON job_ai_runs(job_k, started_at DESC)""")
    # 已有 status 的岗位自动进入跟踪 (幂等)
    c.execute("""INSERT OR IGNORE INTO job_tracking(k, tracked, created_at, updated_at)
        SELECT k, 1, COALESCE(first_seen,''), COALESCE(first_seen,'')
        FROM jobs WHERE COALESCE(status,'') != ''""")


def reset_schema_cache():
    """清空 schema 已就绪标记 (测试切库/换 DB 路径时用)。"""
    with _schema_lock:
        _schema_ready_path.clear()


def con():
    DATA.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=5)
    c.row_factory = sqlite3.Row
    ensure_schema(c)
    return c


def get_meta(k, default=""):
    c = con()
    try:
        r = c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else default
    finally:
        c.close()


def set_meta(k, v):
    c = con()
    try:
        c.execute("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))
        c.commit()
    finally:
        c.close()
