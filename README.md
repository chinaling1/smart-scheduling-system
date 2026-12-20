# 智能排课系统 (Smart Course Scheduling System)

基于遗传算法的智能排课系统，专为国际学校及普通学校设计，支持自动排课、冲突检测、多维度课表查看、Excel 导入导出等功能。

## 功能特性

### 核心排课
- **遗传算法排课引擎** — 基于约束满足 + 遗传算法的混合方案，自动生成最优排课方案
- **多维度硬约束检测** — 教师冲突、班级冲突、教室冲突、教师可用性、教师科目资质、教室类型匹配、教室容量检查
- **软约束优化** — 教师时间偏好、课程分布均衡、上午/下午课时均衡、连排要求
- **课程周课时上限** — 同一班级同一课程每周不超过 10 节（硬约束）
- **实时进度展示** — 排课过程可视化，支持随时取消

### 教师管理
- **科目标签选择** — 25 个预定义科目，点击选择，不可手动输入
- **不排课星期** — 按天设置不排课（周一至周日）
- **不排课时间段** — 细化到具体时间段（星期 × 节次网格），精确控制
- **工号可选** — 教师工号非必填

### 课程管理
- **课程即学科** — 无需上级学科，课程本身即为学科，适合国际学校
- **课程代码可选** — 仅需课程名称，代码非必填
- **自定义颜色** — 每门课程可设置显示颜色，课表中直观区分

### 时间段管理
- **自定义排课天数** — 支持 5 天（周一至周五）到 7 天（含周末）
- **自定义每天节次** — 支持 8/10/12 节
- **上午/下午划分** — 可设置上午节次数
- **时间段启停** — 可单独禁用/启用某个时间段

### 数据导入导出
- **Excel 导出** — 完整课表、教师列表、课程列表，多工作表导出
- **智能导入** — 支持 Excel(.xlsx) 和 CSV，列名自动识别（中英文均可）
- **旧课表导入** — 上传旧版 Excel 课表，自动解析课程、教师、教室等信息
- **模板下载** — 各数据类型均可下载含示例数据的模板
- **示例数据** — 一键加载完整示例数据，快速体验

### 课表查看
- **多维度查看** — 按班级 / 按教师 / 按教室
- **网格展示** — 直观的周课表网格，课程颜色区分
- **Excel 导出** — 当前视图一键导出 Excel

### 界面设计
- **简洁易用** — 面向普通教师，隐藏高级参数
- **标签式选择** — 科目、课程等均采用标签选择，减少手动输入
- **响应式布局** — 适配不同屏幕尺寸

## 技术栈

| 组件 | 技术 |
|------|------|
| 后端框架 | FastAPI 0.111 |
| 数据库 | SQLite + SQLAlchemy 2.0 |
| 排课算法 | 约束满足 + 遗传算法 |
| 前端 | HTML / CSS / JavaScript |
| 数据处理 | openpyxl (Excel 读写) |
| 打包 | PyInstaller |
| 测试 | Pytest + HTTPX |

## 项目结构

```
排课系统/
├── src/scheduling_system/          # 主程序包
│   ├── app.py                      # FastAPI 应用入口
│   ├── launcher.py                 # EXE 启动器
│   ├── models/                     # 数据模型层
│   │   ├── database.py             # 数据库连接与迁移
│   │   └── schemas.py              # ORM 模型定义
│   ├── engine/                     # 排课算法引擎
│   │   ├── constraints.py          # 约束定义与检查
│   │   ├── genetic.py              # 遗传算法实现
│   │   └── scheduler.py            # 排课调度服务
│   ├── api/                        # REST API 路由
│   │   ├── teachers.py             # 教师管理
│   │   ├── courses.py              # 课程管理
│   │   ├── classrooms.py           # 教室管理
│   │   ├── classes.py              # 班级管理
│   │   ├── teaching_plans.py       # 教学计划
│   │   ├── timeslots.py            # 时间段管理
│   │   ├── scheduling.py           # 排课控制
│   │   ├── export.py               # 导入导出
│   │   ├── smart_import.py         # 智能导入与模板
│   │   └── schemas.py              # Pydantic 模型
│   └── static/                     # 前端静态文件
│       ├── index.html              # 主页面
│       ├── css/style.css           # 样式表
│       └── js/app.js               # 前端逻辑
├── tests/                          # 测试文件
│   ├── test_models.py              # 模型层测试
│   ├── test_engine.py              # 算法引擎测试
│   ├── test_api.py                 # API 集成测试
│   └── test_import.py              # 导入功能测试
├── requirements.txt                # Python 依赖
├── scheduling_system.spec          # PyInstaller 配置
├── .gitignore
└── README.md
```

## 快速开始

### 环境要求

- Python 3.10+
- Windows / macOS / Linux

### 安装

```bash
git clone https://github.com/YOUR_USERNAME/smart-scheduling-system.git
cd smart-scheduling-system
pip install -r requirements.txt
```

### 启动开发服务

```bash
python src/scheduling_system/app.py
```

启动后访问 `http://localhost:8000` 打开系统界面。

API 文档：`http://localhost:8000/docs`

### 打包为 EXE

```bash
python -m PyInstaller scheduling_system.spec --noconfirm
```

生成的 EXE 位于 `dist/智能排课系统/` 目录下。

### 运行测试

```bash
python -m pytest tests/ -v
```

## 使用指南

### 1. 初始化时间段

进入「时间段」页面，选择排课天数和每天节次，点击「初始化」。

### 2. 录入基础数据

通过「教师管理」「课程管理」「教室管理」「班级管理」页面录入数据，或使用「导入导出」页面一键加载示例数据。

### 3. 创建教学计划

在「教学计划」页面，为每个班级的每门课程指定教师和周课时数。

### 4. 一键排课

进入「智能排课」页面，点击「一键排课」，等待算法完成。

### 5. 查看课表

在「课表查看」页面，按班级/教师/教室查看排课结果，支持导出 Excel。

## API 概览

| 模块 | 端点 | 说明 |
|------|------|------|
| 教师 | `GET/POST/PUT/DELETE /api/teachers` | 教师 CRUD |
| 课程 | `GET/POST/PUT/DELETE /api/courses` | 课程 CRUD |
| 教室 | `GET/POST/PUT/DELETE /api/classrooms` | 教室 CRUD |
| 班级 | `GET/POST/PUT/DELETE /api/classes` | 班级 CRUD |
| 教学计划 | `GET/POST/PUT/DELETE /api/teaching-plans` | 教学计划 CRUD |
| 时间段 | `GET/POST /api/timeslots` | 时间段管理 |
| 时间段初始化 | `POST /api/timeslots/init-custom` | 自定义初始化 |
| 排课触发 | `POST /api/scheduling/trigger` | 启动排课 |
| 排课状态 | `GET /api/scheduling/status` | 查询进度 |
| 排课结果 | `GET /api/scheduling/result` | 获取结果 |
| 课表查看 | `GET /api/scheduling/timetable` | 按维度查看 |
| Excel 导出 | `GET /api/export/schedule/excel` | 导出课表 |
| 智能导入 | `POST /api/export/import/{entity}` | 导入数据 |
| 旧课表导入 | `POST /api/export/import-timetable` | 导入旧课表 |
| 模板下载 | `GET /api/export/template/{entity}` | 下载模板 |
| 示例数据 | `POST /api/export/sample-data` | 加载示例 |

## 约束规则

### 硬约束（违反则方案不可行）

| 约束 | 说明 |
|------|------|
| 教师冲突 | 同一教师同一时间只能上一门课 |
| 班级冲突 | 同一班级同一时间只能有一门课 |
| 教室冲突 | 同一教室同一时间只能安排一门课 |
| 教师不可用时间 | 教师标记的不排课时间段不可排课 |
| 教师不排课星期 | 教师标记的不排课星期不可排课 |
| 教师科目资质 | 教师只能教授其科目范围内的课程 |
| 教室类型匹配 | 课程要求的教室类型必须匹配 |
| 教室容量 | 教室容量不少于班级人数 |
| 课程周课时上限 | 同一班级同一课程每周不超过 10 节 |

### 软约束（违反则扣分）

| 约束 | 说明 |
|------|------|
| 教师时间偏好 | 尽量安排在教师偏好的时间段 |
| 课程分布均衡 | 同一课程不宜集中在同一天 |
| 上午/下午均衡 | 上午和下午课时尽量均衡 |

## 版本历史

- **v2.0.0** — 教师不排课细化到时间段、移除学分设定、课程周课时上限 10 节、Excel 导出、旧课表导入、UI 简化优化
- **v1.0.0** — 初始版本：排课引擎 + API + Web 界面 + EXE 打包

## 开源协议

本项目基于 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE) 授权：对除 Anthropic, PBC 及其关联方/自动化系统外的所有人授予 MIT 条款，可自由使用、修改和分发。

## 贡献

欢迎提交 Issue 和 Pull Request。
