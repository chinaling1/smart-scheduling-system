"""数据导入导出 API — CSV/JSON 格式"""

import csv
import io
import json
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from scheduling_system.models.database import get_db
from scheduling_system.models.schemas import Teacher, Course, Classroom, SchoolClass, TeachingPlan, Timeslot, Schedule

router = APIRouter(prefix="/api/export", tags=["导入导出"])


@router.get("/teachers/csv")
def export_teachers_csv(db: Session = Depends(get_db)):
    """导出教师数据为CSV"""
    teachers = db.query(Teacher).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "姓名", "工号", "院系", "职称", "每日最大课时", "每周最大课时"])
    for t in teachers:
        writer.writerow([t.id, t.name, t.employee_id, t.department, t.title, t.max_hours_per_day, t.max_hours_per_week])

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


@router.post("/import/teachers/csv")
async def import_teachers_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """导入教师数据（CSV）"""
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="请上传CSV文件")

    content = await file.read()
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    count = 0
    errors = []
    for i, row in enumerate(reader, start=2):
        try:
            employee_id = row.get("工号", "").strip()
            name = row.get("姓名", "").strip()
            if not employee_id or not name:
                continue
            existing = db.query(Teacher).filter(Teacher.employee_id == employee_id).first()
            if existing:
                existing.name = name
                existing.department = row.get("院系", "").strip() or None
                existing.title = row.get("职称", "").strip() or None
            else:
                teacher = Teacher(
                    name=name,
                    employee_id=employee_id,
                    department=row.get("院系", "").strip() or None,
                    title=row.get("职称", "").strip() or None,
                    max_hours_per_day=int(row.get("每日最大课时", 8)),
                    max_hours_per_week=int(row.get("每周最大课时", 30)),
                )
                db.add(teacher)
            count += 1
        except Exception as e:
            errors.append(f"第{i}行: {str(e)}")

    db.commit()
    return {"success": True, "imported": count, "errors": errors}


@router.get("/template/teachers/csv")
def download_teacher_template():
    """下载教师导入模板"""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["姓名", "工号", "院系", "职称", "每日最大课时", "每周最大课时"])
    writer.writerow(["张老师", "T001", "计算机系", "教授", "6", "20"])
    writer.writerow(["李老师", "T002", "数学系", "副教授", "8", "24"])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=teacher_template.csv"},
    )
