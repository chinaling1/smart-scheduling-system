"""排课系统 EXE 启动器 — 初始化数据库、启动服务器、打开浏览器"""

import os
import sys
import time
import threading
import webbrowser
from pathlib import Path


def get_base_dir() -> Path:
    """获取基础目录（支持 PyInstaller 打包环境）"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包环境
        return Path(sys.executable).parent
    return Path(__file__).parent.parent.parent


def setup_environment():
    """设置环境变量和路径"""
    base_dir = get_base_dir()
    
    # 设置数据库目录为 EXE 同目录
    os.environ['SCHEDULING_DB_DIR'] = str(base_dir)
    
    # 将 src 目录加入 Python 路径（开发环境）
    if not getattr(sys, 'frozen', False):
        src_dir = str(base_dir / 'src')
        if src_dir not in sys.path:
            sys.path.insert(0, src_dir)


def open_browser_delayed(url: str, delay: float = 2.0):
    """延迟打开浏览器（等待服务器启动）"""
    def _open():
        time.sleep(delay)
        webbrowser.open(url)
    threading.Thread(target=_open, daemon=True).start()


def main():
    """主入口"""
    setup_environment()
    
    from scheduling_system.models.database import init_db
    from scheduling_system.app import app
    
    # 初始化数据库
    init_db()
    
    host = "127.0.0.1"
    port = 8000
    url = f"http://{host}:{port}"
    
    print("=" * 50)
    print("  智能排课系统 v1.0.0")
    print("=" * 50)
    print(f"  服务地址: {url}")
    print(f"  API文档:  {url}/docs")
    print("  按 Ctrl+C 退出")
    print("=" * 50)
    
    # 延迟打开浏览器
    open_browser_delayed(url)
    
    # 启动服务器
    import uvicorn
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
