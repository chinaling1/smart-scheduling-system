"""数据导入导出 API — Excel/CSV/JSON 格式，全实体智能导入"""

import csv
import io
import json
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session


def _content_disposition(filename: str) -> str:
    """生成 Content-Disposition 头，兼容中文文件名"""
    ascii_name = filename.encode("ascii", "replace").decode("ascii")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"

from scheduling_system.models.database import get_db
from scheduling_system.models.schemas import Teacher, Course, Classroom, SchoolClass, TeachingPlan, Schedule, Timeslot
from scheduling_system.api.smart_import import smart_import, generate_template, load_sample_data, TEMPLATES, import_timetable_from_excel

router = APIRouter(prefix="/api/export", tags=["导入导出"])


# ──────────────────────────────────────────────
#  导出
# ──────────────────────────────────────────────

@router.get("/teachers/csv")
def export_teachers_csv(db: Session = Depends(get_db)):
    """导出教师数据为CSV"""
    teachers = db.query(Teacher).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "姓名", "工号", "院系", "职称"])
    for t in teachers:
        writer.writerow([t.id, t.name, t.employee_id or "", t.department or "", t.title or ""])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=teachers.csv"},
    )


@router.get("/courses/csv")
def export_courses_csv(db: Session = Depends(get_db)):
    """导出课程数据为CSV"""
    courses = db.query(Course).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "课程名称", "课程代码", "学分学时", "课程类型", "颜色"])
    for c in courses:
        writer.writerow([c.id, c.name, c.code, c.credit_hours, c.course_type, c.color])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=courses.csv"},
    )


@router.get("/schedule/json")
def export_schedule_json(db: Session = Depends(get_db)):
    """导出排课结果为JSON"""
    schedules = db.query(Schedule).all()
    result = []
    for s in schedules:
        plan = s.teaching_plan
        ts = s.timeslot
        room = s.classroom
        result.append({
            "teaching_plan_id": s.teaching_plan_id,
            "day_of_week": ts.day_of_week if ts else 0,
            "period": ts.period if ts else 0,
            "start_time": ts.start_time if ts else "",
            "end_time": ts.end_time if ts else "",
            "teacher_name": plan.teacher.name if plan and plan.teacher else "",
            "class_name": plan.school_class.name if plan and plan.school_class else "",
            "course_name": plan.course.name if plan and plan.course else "",
            "classroom_name": room.name if room else "",
        })

    return {"success": True, "data": result}


# ──────────────────────────────────────────────
#  智能导入（Excel / CSV）
# ──────────────────────────────────────────────

@router.post("/import/{entity}")
async def import_entity(
    entity: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """智能导入 — 支持 Excel(.xlsx) 和 CSV 格式

    支持的实体类型: teachers, courses, classrooms, classes, teaching_plans

    列名自动匹配，无需严格按照模板格式。
    教学计划支持按名称引用教师、课程、班级。
    """
    if entity not in TEMPLATES:
        raise HTTPException(status_code=400, detail=f"不支持的实体类型: {entity}，可选: {', '.join(TEMPLATES.keys())}")

    content = await file.read()
    result = smart_import(content, file.filename or "", entity, db)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["errors"])

    return result


# 兼容旧版 API
@router.post("/import/teachers/csv")
async def import_teachers_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """导入教师数据（CSV）— 兼容旧版"""
    content = await file.read()
    result = smart_import(content, file.filename or "teachers.csv", "teachers", db)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["errors"])
    return result


# ──────────────────────────────────────────────
#  模板下载
# ──────────────────────────────────────────────

@router.get("/template/{entity}")
def download_template(
    entity: str,
    fmt: str = Query("xlsx", description="格式: xlsx 或 csv"),
):
    """下载导入模板（Excel 或 CSV 格式）"""
    if entity not in TEMPLATES:
        raise HTTPException(status_code=400, detail=f"不支持的实体类型: {entity}")

    try:
        content, filename = generate_template(entity, fmt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if fmt == "xlsx" else "text/csv"
    return StreamingResponse(
        iter([content]),
        media_type=media_type,
        headers={"Content-Disposition": _content_disposition(filename)},
    )


# 兼容旧版 API
@router.get("/template/teachers/csv")
def download_teacher_template_csv():
    """下载教师导入模板（CSV）— 兼容旧版"""
    content, filename = generate_template("teachers", "csv")
    return StreamingResponse(
        iter([content]),
        media_type="text/csv",
        headers={"Content-Disposition": _content_disposition(filename)},
    )


# ──────────────────────────────────────────────
#  一键加载示例数据
# ──────────────────────────────────────────────

@router.post("/sample-data")
def load_sample_data_api(db: Session = Depends(get_db)):
    """一键加载示例数据 — 方便用户快速体验系统"""
    results = load_sample_data(db)
    total = sum(results.values())
    return {
        "success": True,
        "message": f"已加载 {total} 条示例数据",
        "details": results,
    }


# ──────────────────────────────────────────────
#  Excel 导出
# ──────────────────────────────────────────────

_DAY_NAMES = {1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五", 6: "周六", 7: "周日"}


def _build_schedule_grid(schedules: list, timeslots: list) -> dict:
    """将排课数据组织为网格结构

    Args:
        schedules: 排课记录列表，每条含 day_of_week, period, course_name, teacher_name, classroom_name 等
        timeslots: 时间段列表

    Returns:
        {
            "days": [1, 2, 3, ...],          # 涉及的星期
            "max_period": int,                # 最大节次
            "grid": {                         # grid[period][day] = 单元格文本
                1: {1: "数学\\n张老师\\nA101", 2: "...", ...},
                2: {1: "...", ...},
                ...
            }
        }
    """
    days_set = set()
    max_period = 0
    grid = {}

    for s in schedules:
        day = s.get("day_of_week", 0)
        period = s.get("period", 0)
        if day == 0 or period == 0:
            continue
        days_set.add(day)
        if period > max_period:
            max_period = period

        course_name = s.get("course_name", "")
        teacher_name = s.get("teacher_name", "")
        classroom_name = s.get("classroom_name", "")

        parts = [course_name]
        if teacher_name:
            parts.append(teacher_name)
        if classroom_name:
            parts.append(classroom_name)
        cell_text = "\n".join(parts)

        if period not in grid:
            grid[period] = {}
        grid[period][day] = cell_text

    # 从时间段中补充星期和节次信息
    for ts in timeslots:
        days_set.add(ts.day_of_week)
        if ts.period > max_period:
            max_period = ts.period

    if not max_period:
        max_period = 8

    days = sorted(days_set) if days_set else [1, 2, 3, 4, 5]

    return {
        "days": days,
        "max_period": max_period,
        "grid": grid,
    }


def _write_grid_to_ws(ws, grid_data: dict, title: str = ""):
    """将网格数据写入Excel工作表

    行 = 节次（第1节, 第2节...），列 = 星期（周一, 周二...）
    """
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="4A90D9", end_color="4A90D9", fill_type="solid")
    title_font = Font(bold=True, size=14)
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    days = grid_data["days"]
    max_period = grid_data["max_period"]
    grid = grid_data["grid"]

    row_offset = 1
    if title:
        ws.cell(row=1, column=1, value=title).font = title_font
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(days) + 1)
        row_offset = 2

    # 写表头：第一列空白或写"节次"，后续列写星期
    ws.cell(row=row_offset, column=1, value="节次").font = header_font
    ws.cell(row=row_offset, column=1).fill = header_fill
    ws.cell(row=row_offset, column=1).alignment = center_align
    ws.cell(row=row_offset, column=1).border = thin_border

    for col_idx, day in enumerate(days, 2):
        cell = ws.cell(row=row_offset, column=col_idx, value=_DAY_NAMES.get(day, f"星期{day}"))
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border

    # 写数据行
    for period in range(1, max_period + 1):
        row_idx = row_offset + period
        # 节次标签
        cell = ws.cell(row=row_idx, column=1, value=f"第{period}节")
        cell.font = Font(bold=True)
        cell.alignment = center_align
        cell.border = thin_border
        cell.fill = PatternFill(start_color="E8F0FE", end_color="E8F0FE", fill_type="solid")

        for col_idx, day in enumerate(days, 2):
            cell_text = grid.get(period, {}).get(day, "")
            cell = ws.cell(row=row_idx, column=col_idx, value=cell_text if cell_text else "")
            cell.alignment = center_align
            cell.border = thin_border

    # 设置列宽
    ws.column_dimensions["A"].width = 10
    for col_idx in range(2, len(days) + 2):
        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = 22

    # 冻结首行和首列
    ws.freeze_panes = ws.cell(row=row_offset + 1, column=2)


def _get_schedule_list(db: Session, view: str = None, entity_id: int = None) -> list:
    """从数据库获取排课记录列表"""
    schedules = db.query(Schedule).all()
    result = []
    for s in schedules:
        plan = s.teaching_plan
        if not plan:
            continue
        # 按视图过滤
        if view == "class" and entity_id and plan.class_id != entity_id:
            continue
        if view == "teacher" and entity_id and plan.teacher_id != entity_id:
            continue
        if view == "room" and entity_id and s.classroom_id != entity_id:
            continue

        ts = s.timeslot
        room = s.classroom
        teacher = plan.teacher
        course = plan.course
        cls = plan.school_class

        result.append({
            "id": s.id,
            "day_of_week": ts.day_of_week if ts else 0,
            "period": ts.period if ts else 0,
            "start_time": ts.start_time if ts else "",
            "end_time": ts.end_time if ts else "",
            "teacher_name": teacher.name if teacher else "",
            "teacher_id": plan.teacher_id,
            "class_name": cls.name if cls else "",
            "class_id": plan.class_id,
            "course_name": course.name if course else "",
            "course_id": plan.course_id,
            "course_color": course.color if course else "#4A90D9",
            "classroom_name": room.name if room else "",
            "classroom_id": s.classroom_id,
        })
    return result


@router.get("/schedule/excel")
def export_schedule_excel(
    view: str = Query(None, description="视图类型: class/teacher/room"),
    entity_id: int = Query(None, description="实体ID"),
    db: Session = Depends(get_db),
):
    """导出排课结果为Excel

    - 不带参数：导出完整课表，包含多个工作表（总课表、按班级、按教师、按教室）
    - 带view和entity_id参数：导出指定班级/教师/教室的课表
    """
    from openpyxl import Workbook

    schedules = _get_schedule_list(db, view, entity_id)
    timeslots = db.query(Timeslot).all()

    if not schedules:
        raise HTTPException(status_code=404, detail="暂无排课结果，无法导出")

    wb = Workbook()

    if view and entity_id:
        # 单一视图导出
        ws = wb.active
        grid_data = _build_schedule_grid(schedules, timeslots)
        title = f"课表（{view}ID: {entity_id}）"
        _write_grid_to_ws(ws, grid_data, title)
    else:
        # 完整导出：多个工作表
        # 1. 总课表
        ws_all = wb.active
        ws_all.title = "总课表"
        grid_data = _build_schedule_grid(schedules, timeslots)
        _write_grid_to_ws(ws_all, grid_data, "总课表")

        # 2. 按班级
        class_ids = sorted(set(s["class_id"] for s in schedules if s["class_id"]))
        for cid in class_ids:
            class_schedules = [s for s in schedules if s["class_id"] == cid]
            cls = db.query(SchoolClass).filter(SchoolClass.id == cid).first()
            class_name = cls.name if cls else f"班级{cid}"
            ws_cls = wb.create_sheet(title=f"班级-{class_name}"[:31])
            grid_data = _build_schedule_grid(class_schedules, timeslots)
            _write_grid_to_ws(ws_cls, grid_data, f"班级课表 - {class_name}")

        # 3. 按教师
        teacher_ids = sorted(set(s["teacher_id"] for s in schedules if s["teacher_id"]))
        for tid in teacher_ids:
            teacher_schedules = [s for s in schedules if s["teacher_id"] == tid]
            teacher = db.query(Teacher).filter(Teacher.id == tid).first()
            teacher_name = teacher.name if teacher else f"教师{tid}"
            ws_t = wb.create_sheet(title=f"教师-{teacher_name}"[:31])
            grid_data = _build_schedule_grid(teacher_schedules, timeslots)
            _write_grid_to_ws(ws_t, grid_data, f"教师课表 - {teacher_name}")

        # 4. 按教室
        room_ids = sorted(set(s["classroom_id"] for s in schedules if s["classroom_id"]))
        for rid in room_ids:
            room_schedules = [s for s in schedules if s["classroom_id"] == rid]
            room = db.query(Classroom).filter(Classroom.id == rid).first()
            room_name = room.name if room else f"教室{rid}"
            ws_r = wb.create_sheet(title=f"教室-{room_name}"[:31])
            grid_data = _build_schedule_grid(room_schedules, timeslots)
            _write_grid_to_ws(ws_r, grid_data, f"教室课表 - {room_name}")

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _content_disposition("排课结果.xlsx")},
    )


@router.get("/teachers/excel")
def export_teachers_excel(db: Session = Depends(get_db)):
    """导出教师数据为Excel"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    teachers = db.query(Teacher).all()
    wb = Workbook()
    ws = wb.active
    ws.title = "教师列表"

    headers = ["ID", "姓名", "工号", "院系", "职称", "可授科目"]
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="4A90D9", end_color="4A90D9", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )
    center_align = Alignment(horizontal="center", vertical="center")

    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border

    import json as _json
    for row_idx, t in enumerate(teachers, 2):
        subjects_str = ""
        if t.subjects:
            try:
                subjects_list = _json.loads(t.subjects)
                subjects_str = ", ".join(subjects_list)
            except (ValueError, TypeError):
                subjects_str = t.subjects
        row_data = [t.id, t.name, t.employee_id or "", t.department or "", t.title or "", subjects_str]
        for col_idx, val in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.border = thin_border
            cell.alignment = center_align

    # 自动列宽
    for col_idx in range(1, len(headers) + 1):
        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = max(len(headers[col_idx - 1]) * 2 + 4, 15)

    ws.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _content_disposition("教师列表.xlsx")},
    )


@router.get("/courses/excel")
def export_courses_excel(db: Session = Depends(get_db)):
    """导出课程数据为Excel"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    courses = db.query(Course).all()
    wb = Workbook()
    ws = wb.active
    ws.title = "课程列表"

    headers = ["ID", "课程名称", "课程代码", "学分学时", "课程类型", "颜色"]
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="4A90D9", end_color="4A90D9", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )
    center_align = Alignment(horizontal="center", vertical="center")

    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border

    for row_idx, c in enumerate(courses, 2):
        row_data = [c.id, c.name, c.code or "", c.credit_hours, c.course_type or "", c.color or ""]
        for col_idx, val in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.border = thin_border
            cell.alignment = center_align

    # 自动列宽
    for col_idx in range(1, len(headers) + 1):
        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = max(len(headers[col_idx - 1]) * 2 + 4, 15)

    ws.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _content_disposition("课程列表.xlsx")},
    )


# ──────────────────────────────────────────────
#  旧课表导入
# ──────────────────────────────────────────────

@router.post("/import-timetable")
async def import_timetable(
    file: UploadFile = File(...),
    class_name: str = Query("导入班级", description="班级名称"),
    semester: str = Query("2025-2026-1", description="学期"),
    db: Session = Depends(get_db),
):
    """导入旧课表（Excel网格格式）

    Excel格式：第一行为星期标签（周一~周五），第一列为节次标签（第1节...）。
    每个单元格包含文本如 "数学(张老师)[A101]" 或仅 "数学"。

    系统将自动解析并创建课程、教师、教室、教学计划和排课记录。
    """
    content = await file.read()
    result = import_timetable_from_excel(content, db, class_name=class_name, semester=semester)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["errors"])

    return result
