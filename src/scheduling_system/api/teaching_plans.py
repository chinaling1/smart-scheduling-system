"""教学计划管理 CRUD API"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from scheduling_system.models.database import get_db
from scheduling_system.models.schemas import TeachingPlan, Teacher, Course, SchoolClass
from scheduling_system.api.schemas import TeachingPlanCreate, TeachingPlanUpdate, TeachingPlanResponse

router = APIRouter(prefix="/api/teaching-plans", tags=["教学计划"])


@router.get("", response_model=List[dict])
def list_plans(skip: int = 0, limit: int = 100, semester: str = None, db: Session = Depends(get_db)):
    """获取教学计划列表（含关联信息）"""
    query = db.query(TeachingPlan)
    if semester:
        query = query.filter(TeachingPlan.semester == semester)
    plans = query.offset(skip).limit(limit).all()
    return [
        {
            "id": p.id,
            "course_id": p.course_id,
            "teacher_id": p.teacher_id,
            "class_id": p.class_id,
            "weekly_hours": p.weekly_hours,
            "semester": p.semester,
            "required_room_type": p.required_room_type,
            "consecutive": p.consecutive,
            "course_name": p.course.name if p.course else "",
            "teacher_name": p.teacher.name if p.teacher else "",
            "class_name": p.school_class.name if p.school_class else "",
        }
        for p in plans
    ]


@router.get("/{plan_id}", response_model=TeachingPlanResponse)
def get_plan(plan_id: int, db: Session = Depends(get_db)):
    """获取教学计划详情"""
    plan = db.query(TeachingPlan).filter(TeachingPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="教学计划不存在")
    return plan


@router.post("", response_model=TeachingPlanResponse)
def create_plan(plan: TeachingPlanCreate, db: Session = Depends(get_db)):
    """创建教学计划"""
    if not db.query(Teacher).filter(Teacher.id == plan.teacher_id).first():
        raise HTTPException(status_code=400, detail="教师不存在")
    if not db.query(Course).filter(Course.id == plan.course_id).first():
        raise HTTPException(status_code=400, detail="课程不存在")
    if not db.query(SchoolClass).filter(SchoolClass.id == plan.class_id).first():
        raise HTTPException(status_code=400, detail="班级不存在")
    db_plan = TeachingPlan(**plan.model_dump())
    db.add(db_plan)
    db.commit()
    db.refresh(db_plan)
    return db_plan


@router.put("/{plan_id}", response_model=TeachingPlanResponse)
def update_plan(plan_id: int, plan: TeachingPlanUpdate, db: Session = Depends(get_db)):
    """更新教学计划"""
    db_plan = db.query(TeachingPlan).filter(TeachingPlan.id == plan_id).first()
    if not db_plan:
        raise HTTPException(status_code=404, detail="教学计划不存在")
    for key, value in plan.model_dump(exclude_unset=True).items():
        setattr(db_plan, key, value)
    db.commit()
    db.refresh(db_plan)
    return db_plan


@router.delete("/{plan_id}")
def delete_plan(plan_id: int, db: Session = Depends(get_db)):
    """删除教学计划"""
    db_plan = db.query(TeachingPlan).filter(TeachingPlan.id == plan_id).first()
    if not db_plan:
        raise HTTPException(status_code=404, detail="教学计划不存在")
    db.delete(db_plan)
    db.commit()
    return {"success": True, "message": "教学计划已删除"}
