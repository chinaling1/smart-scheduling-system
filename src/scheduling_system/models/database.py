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
                conn.execute(text("CREATE TABLE _teachers_new (id INTEGER PRIMARY KEY AUTOINCREMENT, name VARCHAR(50) NOT NULL, employee_id VARCHAR(20) UNIQUE, department VARCHAR(100), title VARCHAR(50), subjects TEXT, preferred_timeslots TEXT, unavailable_timeslots TEXT, unavailable_days TEXT, created_at VARCHAR(30))"))
                conn.execute(text("INSERT INTO _teachers_new (id, name, employee_id, department, title, preferred_timeslots, unavailable_timeslots, created_at) SELECT id, name, employee_id, department, title, preferred_timeslots, unavailable_timeslots, created_at FROM teachers"))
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

        # 迁移：courses 表
        result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='courses'"))
        if result.fetchone():
            cols = conn.execute(text("PRAGMA table_info(courses)")).fetchall()
            col_names = {col[1] for col in cols}

            # 迁移：将 code 列改为可空，移除 credit_hours 列（SQLite 需重建表）
            # 新 schema 不再包含 subject 和 credit_hours 列
            for col in cols:
                if col[1] == "code" and col[3] == 1:  # notnull=1
                    conn.execute(text("CREATE TABLE _courses_new (id INTEGER PRIMARY KEY AUTOINCREMENT, name VARCHAR(100) NOT NULL, code VARCHAR(30) UNIQUE, course_type VARCHAR(20) DEFAULT '必修', color VARCHAR(7) DEFAULT '#4A90D9', created_at VARCHAR(30))"))
                    conn.execute(text("INSERT INTO _courses_new (id, name, code, course_type, color, created_at) SELECT id, name, code, course_type, color, created_at FROM courses"))
                    conn.execute(text("DROP TABLE courses"))
                    conn.execute(text("ALTER TABLE _courses_new RENAME TO courses"))
                    conn.commit()
                    break
            else:
                # code 已可空，检查是否需要移除 credit_hours
                col_names = {col[1] for col in cols}
                if "credit_hours" in col_names:
                    conn.execute(text("CREATE TABLE _courses_new (id INTEGER PRIMARY KEY AUTOINCREMENT, name VARCHAR(100) NOT NULL, code VARCHAR(30) UNIQUE, course_type VARCHAR(20) DEFAULT '必修', color VARCHAR(7) DEFAULT '#4A90D9', created_at VARCHAR(30))"))
                    conn.execute(text("INSERT INTO _courses_new (id, name, code, course_type, color, created_at) SELECT id, name, code, course_type, color, created_at FROM courses"))
                    conn.execute(text("DROP TABLE courses"))
                    conn.execute(text("ALTER TABLE _courses_new RENAME TO courses"))
                    conn.commit()


def reset_db():
    """删除并重建所有数据表（危险操作，仅供开发/测试使用）"""
    from scheduling_system.models import schemas  # noqa: F401
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def get_session() -> Session:
    """获取独立会话（非依赖注入场景）"""
    return SessionLocal()
