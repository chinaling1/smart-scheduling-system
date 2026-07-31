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
    """创建所有数据表（如不存在）"""
    # 确保导入模型以触发表注册
    from scheduling_system.models import schemas  # noqa: F401
    Base.metadata.create_all(bind=engine)


def reset_db():
    """删除并重建所有数据表（危险操作，仅供开发/测试使用）"""
    from scheduling_system.models import schemas  # noqa: F401
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def get_session() -> Session:
    """获取独立会话（非依赖注入场景）"""
    return SessionLocal()
