"""排课系统 FastAPI 主应用"""

import os
import sys
from pathlib import Path

# 确保 src 目录在 Python 路径中
_src_dir = str(Path(__file__).parent.parent)
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware

from scheduling_system.models.database import init_db
from scheduling_system.api import (
    teachers_router,
    courses_router,
    classrooms_router,
    classes_router,
    plans_router,
    timeslots_router,
    scheduling_router,
    export_router,
)

app = FastAPI(
    title="智能排课系统",
    description="基于遗传算法的智能排课系统 API",
    version="1.0.0",
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(teachers_router)
app.include_router(courses_router)
app.include_router(classrooms_router)
app.include_router(classes_router)
app.include_router(plans_router)
app.include_router(timeslots_router)
app.include_router(scheduling_router)
app.include_router(export_router)

# 静态文件目录
_static_dir = Path(__file__).parent / "static"
_static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")


@app.on_event("startup")
def startup():
    """应用启动时初始化数据库"""
    init_db()


@app.get("/api/health")
def health_check():
    """健康检查"""
    return {"status": "ok", "service": "scheduling_system", "version": "1.0.0"}


@app.get("/", response_class=HTMLResponse)
def index():
    """主页 — 返回前端界面"""
    index_file = _static_dir / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return "<html><body><h1>排课系统</h1><p>前端界面尚未部署，请访问 /docs 查看 API 文档</p></body></html>"


def run_server(host: str = "127.0.0.1", port: int = 8000):
    """启动服务器（用于直接运行或打包为EXE）"""
    import uvicorn
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    run_server()
