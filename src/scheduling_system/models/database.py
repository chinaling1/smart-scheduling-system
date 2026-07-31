"""数据库引擎、会话管理、表初始化"""

import os
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from sqlalchemy.engine import Engine

# 数据库文件路径 — 打包为 EXE 后使用可执行文件同目录
_BASE_DIR = Path(getattr(os, '_MEIPASS', Path.cwd())) if hasattr(os, '_MEIPASS') else Path.cwd()
_DB_DIR = Path(os.environ.get("SCHEDULING_DB_DIR", str(_BASE_DIR)))
_DB_PATH = _DB_DIR / "scheduling.db"
DB_URL = f"sqlite:///{_DB_PATH}"

# ORM 基类
Base = declarative_base()

# 引擎配置：开启外键约束
engine = create_engine(
    DB_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)

# SQLite 外键约束默认关闭，需手动开启
@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()

# 会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI 依赖注入：获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """创建所有数据表（如不存在）并执行迁移"""
    # 确保导入模型以触发表注册
    from scheduling_system.models import schemas  # noqa: F401
    Base.metadata.create_all(bind=engine)
    _migrate_db()


def _migrate_db():
    """轻量级数据库迁移：修复旧版 schema 兼容性问题"""
    from sqlalchemy import text
    with engine.connect() as conn:
        # 检查 teachers 表是否存在
        result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='teachers'"))
        if not result.fetchone():
            return

        # 检查 employee_id 列是否仍为 NOT NULL（旧版 schema）
        cols = conn.execute(text("PRAGMA table_info(teachers)")).fetchall()
        col_names = {col[1] for col in cols}
        for col in cols:
            if col[1] == "employee_id" and col[3] == 1:  # notnull=1
                conn.execute(text("CREATE TABLE _teachers_new (id INTEGER PRIMARY KEY AUTOINCREMENT, name VARCHAR(50) NOT NULL, employee_id VARCHAR(20) UNIQUE, department VARCHAR(100), title VARCHAR(50), max_hours_per_day INTEGER DEFAULT 8, max_hours_per_week INTEGER DEFAULT 30, preferred_timeslots TEXT, unavailable_timeslots TEXT, created_at VARCHAR(30))"))
                conn.execute(text("INSERT INTO _teachers_new SELECT id, name, employee_id, department, title, max_hours_per_day, max_hours_per_week, preferred_timeslots, unavailable_timeslots, created_at FROM teachers"))
                conn.execute(text("DROP TABLE teachers"))
                conn.execute(text("ALTER TABLE _teachers_new RENAME TO teachers"))
                conn.commit()
                break

        # 迁移：为 teachers 表添加新列
        cols = conn.execute(text("PRAGMA table_info(teachers)")).fetchall()
        col_names = {col[1] for col in cols}
        if "subjects" not in col_names:
            conn.execute(text("ALTER TABLE teachers ADD COLUMN subjects TEXT"))
        if "unavailable_days" not in col_names:
            conn.execute(text("ALTER TABLE teachers ADD COLUMN unavailable_days TEXT"))
        conn.commit()

        # 迁移：为 courses 表添加 subject 列
        result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='courses'"))
        if result.fetchone():
            cols = conn.execute(text("PRAGMA table_info(courses)")).fetchall()
            col_names = {col[1] for col in cols}
            if "subject" not in col_names:
                conn.execute(text("ALTER TABLE courses ADD COLUMN subject VARCHAR(50)"))
                conn.commit()


def reset_db():
    """删除并重建所有数据表（危险操作，仅供开发/测试使用）"""
    from scheduling_system.models import schemas  # noqa: F401
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def get_session() -> Session:
    """获取独立会话（非依赖注入场景）"""
    return SessionLocal()
