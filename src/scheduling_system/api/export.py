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
from scheduling_system.models.schemas import Teacher, Course, Classroom, SchoolClass, TeachingPlan, Schedule
from scheduling_system.api.smart_import import smart_import, generate_template, load_sample_data, TEMPLATES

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
    writer.writerow(["ID", "姓名", "工号", "院系", "职称", "每日最大课时", "每周最大课时"])
    for t in teachers:
        writer.writerow([t.id, t.name, t.employee_id or "", t.department or "", t.title or "", t.max_hours_per_day, t.max_hours_per_week])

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
