# 排课系统技术架构文档

## 1. 系统概述

排课系统是一个基于 Python 的智能排课桌面应用，采用 FastAPI 提供 REST API 服务，SQLite 作为嵌入式数据库，前端使用 HTML/CSS/JS，最终通过 PyInstaller 打包为 Windows EXE。

## 2. 架构分层

```
┌──────────────────────────────────────┐
│         前端 (HTML/CSS/JS)            │  ← 浏览器渲染
├──────────────────────────────────────┤
│      FastAPI REST API 层              │  ← 路由、参数校验、响应序列化
├──────────────────────────────────────┤
│      排课算法引擎层                    │  ← 约束建模 + 遗传算法
├──────────────────────────────────────┤
│      数据模型层 (SQLAlchemy ORM)       │  ← 对象关系映射
├──────────────────────────────────────┤
│      SQLite 数据库                    │  ← 嵌入式存储
└──────────────────────────────────────┘
```

## 3. 核心模块说明

### 3.1 数据模型层 (models/)
- `database.py`: 数据库引擎、会话管理、表初始化
- `schemas.py`: ORM 模型 — 课程、教师、教室、班级、教学计划、时间段、排课结果、约束规则

### 3.2 排课算法引擎 (engine/)
- `constraints.py`: 硬约束（教师/教室/班级不冲突）和软约束（偏好、分布）定义
- `genetic.py`: 遗传算法实现 — 种群初始化、交叉、变异、选择、适应度评估
- `scheduler.py`: 排课调度器 — 整合约束和算法，提供排课任务接口

### 3.3 API 层 (api/)
- `courses.py`: 课程 CRUD — GET/POST/PUT/DELETE
- `teachers.py`: 教师 CRUD
- `classrooms.py`: 教室 CRUD
- `classes.py`: 班级 CRUD
- `scheduling.py`: 排课触发、状态查询、结果获取、手动调课、冲突检测
- `export.py`: Excel/CSV 数据导入导出

### 3.4 前端 (static/)
- 单页应用，使用原生 HTML/CSS/JS
- 课表以网格表格形式渲染，支持拖拽调课

## 4. 数据库 ER 关系

```
Teacher ──┐
          ├── TeachingPlan ──── Course
Class ────┘          │
                    │
Classroom ──────────┤
                    │
Timeslot ───────────┤
                    │
              Schedule (排课结果)
```

## 5. 排课算法流程

1. **输入**: 教学计划列表（课程+教师+班级+周课时）
2. **约束建模**: 将硬约束（不冲突）和软约束（偏好）形式化
3. **种群初始化**: 随机生成 N 个排课方案
4. **遗传进化**: 选择→交叉→变异→评估，迭代 G 代
5. **输出**: 适应度最高的排课方案

## 6. API 接口列表

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | /api/teachers | 获取教师列表 |
| POST | /api/teachers | 创建教师 |
| PUT | /api/teachers/{id} | 更新教师 |
| DELETE | /api/teachers/{id} | 删除教师 |
| GET | /api/courses | 获取课程列表 |
| POST | /api/courses | 创建课程 |
| GET | /api/classrooms | 获取教室列表 |
| POST | /api/classrooms | 创建教室 |
| GET | /api/classes | 获取班级列表 |
| POST | /api/classes | 创建班级 |
| GET | /api/teaching-plans | 获取教学计划 |
| POST | /api/teaching-plans | 创建教学计划 |
| POST | /api/scheduling/trigger | 触发排课 |
| GET | /api/scheduling/result | 获取排课结果 |
| PUT | /api/scheduling/adjust | 手动调课 |
| GET | /api/scheduling/timetable | 获取课表 |
| GET | /api/export/excel | 导出Excel |
| POST | /api/import/excel | 导入Excel |
