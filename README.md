# 排课系统 (Course Scheduling System)

## 项目简介
基于 Python + FastAPI 构建的智能排课系统，支持自动排课、冲突检测、手动调课、课表管理等功能，最终打包为 Windows EXE 桌面应用。

## 技术栈
- **后端框架**: FastAPI (Python 3.10+)
- **数据库**: SQLite + SQLAlchemy ORM
- **排课算法**: 约束满足 + 遗传算法混合方案
- **前端**: HTML/CSS/JavaScript (内嵌Web服务)
- **打包**: PyInstaller (生成 EXE)

## 项目结构
```
排课系统/
├── src/scheduling_system/     # 主程序包
│   ├── __init__.py
│   ├── app.py                 # FastAPI 应用入口
│   ├── models/                # 数据模型层
│   │   ├── __init__.py
│   │   ├── database.py        # 数据库连接
│   │   └── schemas.py         # ORM 模型定义
│   ├── engine/                # 排课算法引擎
│   │   ├── __init__.py
│   │   ├── constraints.py     # 约束定义
│   │   ├── genetic.py         # 遗传算法
│   │   └── scheduler.py       # 排课调度器
│   ├── api/                   # REST API 路由
│   │   ├── __init__.py
│   │   ├── courses.py         # 课程管理API
│   │   ├── teachers.py        # 教师管理API
│   │   ├── classrooms.py      # 教室管理API
│   │   ├── classes.py         # 班级管理API
│   │   ├── scheduling.py      # 排课API
│   │   └── export.py          # 数据导入导出API
│   └── static/                # 前端静态文件
│       ├── css/
│       └── js/
├── tests/                     # 测试文件
├── docs/                      # 文档
├── requirements.txt           # Python 依赖
├── build_exe.py               # EXE 打包脚本
└── README.md                  # 项目说明
```

## 快速开始

### 安装依赖
```bash
pip install -r requirements.txt
```

### 启动服务
```bash
python src/scheduling_system/app.py
```

### 打包为 EXE
```bash
python build_exe.py
```

## API 文档
启动服务后访问 `http://localhost:8000/docs` 查看 Swagger API 文档。

## 版本历史
- v1.0.0 - 初始版本：排课引擎 + API + Web界面 + EXE打包
