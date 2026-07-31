"""排课调度 API — 触发排课、状态查询、结果获取、手动调课、冲突检测"""

import time as _time
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from scheduling_system.models.database import get_db, get_session
from scheduling_system.models.schemas import Schedule, TeachingPlan, Timeslot, Classroom, Teacher, Course, SchoolClass
from scheduling_system.engine.scheduler import (
    scheduler_service, build_context_from_db, SchedulingResult, TaskStatus,
)
from scheduling_system.engine.genetic import GeneticConfig
from scheduling_system.engine.constraints import SchedulingContext, ConstraintChecker
from scheduling_system.api.schemas import ScheduleTriggerRequest, ScheduleAdjustRequest, ScheduleResponse

router = APIRouter(prefix="/api/scheduling", tags=["排课调度"])


@router.post("/trigger")
def trigger_scheduling(req: ScheduleTriggerRequest, db: Session = Depends(get_db)):
    """触发排课任务"""
    if scheduler_service.is_running:
        raise HTTPException(status_code=409, detail="已有排课任务正在运行")

    # 检查必要数据
    plans = db.query(TeachingPlan).all()
    timeslots = db.query(Timeslot).filter(Timeslot.is_available == True).all()
    if not plans:
        raise HTTPException(status_code=400, detail="没有教学计划，无法排课")
    if not timeslots:
        raise HTTPException(status_code=400, detail="没有可用时间段，无法排课")

    # 构建上下文
    context = build_context_from_db(db)

    # 构建配置
    config = GeneticConfig(
        population_size=req.population_size,
        generations=req.generations,
        crossover_rate=req.crossover_rate,
        mutation_rate=req.mutation_rate,
        elite_count=req.elite_count,
    )

    def on_complete(result: SchedulingResult):
        """排课完成后保存到数据库（使用独立会话避免线程冲突）"""
        if result.status == TaskStatus.COMPLETED:
            session = get_session()
            try:
                _save_schedule_to_db(result.schedule, session)
            finally:
                session.close()

    task_id = scheduler_service.trigger(context, config, on_complete)
    return {"success": True, "task_id": task_id, "message": "排课任务已启动"}


@router.get("/status")
def get_scheduling_status():
    """获取排课任务状态"""
    return scheduler_service.get_status()


@router.get("/result")
def get_scheduling_result(db: Session = Depends(get_db)):
    """获取排课结果（从数据库读取已保存的排课）"""
    schedules = db.query(Schedule).all()
    if not schedules:
        # 尝试从内存获取
        result = scheduler_service.get_result()
        if result:
            return {"success": True, "schedule": result.schedule, "from_memory": True}
        raise HTTPException(status_code=404, detail="暂无排课结果")

    # 构建详细结果
    details = []
    for s in schedules:
        plan = s.teaching_plan
        if not plan:
            continue
        teacher = plan.teacher
        course = plan.course
        cls = plan.school_class
        ts = s.timeslot
        room = s.classroom
        details.append({
            "id": s.id,
            "teaching_plan_id": s.teaching_plan_id,
            "classroom_id": s.classroom_id,
            "timeslot_id": s.timeslot_id,
            "day_of_week": ts.day_of_week if ts else 0,
            "period": ts.period if ts else 0,
            "start_time": ts.start_time if ts else "",
            "end_time": ts.end_time if ts else "",
            "teacher_name": teacher.name if teacher else "",
            "class_name": cls.name if cls else "",
            "course_name": course.name if course else "",
            "course_color": course.color if course else "#4A90D9",
            "classroom_name": room.name if room else "",
            "week_type": s.week_type,
            "is_manual": s.is_manual,
        })

    return {"success": True, "schedule": details, "from_memory": False}


@router.get("/timetable")
def get_timetable(view: str = "class", entity_id: int = None, db: Session = Depends(get_db)):
    """获取课表视图

    Args:
        view: 视图类型 class/teacher/room
        entity_id: 实体ID
    """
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

        teacher = plan.teacher
        course = plan.course
        cls = plan.school_class
        ts = s.timeslot
        room = s.classroom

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
            "is_manual": s.is_manual,
        })

    return {"success": True, "timetable": result}


@router.put("/adjust")
def adjust_schedule(req: ScheduleAdjustRequest, db: Session = Depends(get_db)):
    """手动调课"""
    s = db.query(Schedule).filter(Schedule.id == req.schedule_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="排课记录不存在")

    if req.new_timeslot_id:
        ts = db.query(Timeslot).filter(Timeslot.id == req.new_timeslot_id).first()
        if not ts:
            raise HTTPException(status_code=400, detail="时间段不存在")
        s.timeslot_id = req.new_timeslot_id

    if req.new_classroom_id is not None:
        room = db.query(Classroom).filter(Classroom.id == req.new_classroom_id).first()
        if not room:
            raise HTTPException(status_code=400, detail="教室不存在")
        s.classroom_id = req.new_classroom_id

    s.is_manual = True
    db.commit()

    # 检查调整后的冲突
    conflicts = _check_conflicts_for_schedule(s, db)

    return {"success": True, "message": "调课成功", "conflicts": conflicts}


@router.get("/conflicts")
def check_conflicts(db: Session = Depends(get_db)):
    """检查当前排课的冲突"""
    schedules = db.query(Schedule).all()
    if not schedules:
        return {"success": True, "conflicts": [], "total": 0}

    # 构建上下文并检查
    context = build_context_from_db(db)
    chrom = [(s.teaching_plan_id, s.timeslot_id, s.classroom_id) for s in schedules]
    checker = ConstraintChecker(context)
    report = checker.get_violation_report(chrom)

    return {"success": True, **report}


@router.delete("/clear")
def clear_schedule(db: Session = Depends(get_db)):
    """清空排课结果"""
    count = db.query(Schedule).count()
    db.query(Schedule).delete()
    db.commit()
    return {"success": True, "message": f"已清空{count}条排课记录"}


@router.post("/cancel")
def cancel_scheduling():
    """取消正在进行的排课任务"""
    if not scheduler_service.is_running:
        raise HTTPException(status_code=400, detail="没有正在运行的排课任务")
    scheduler_service.cancel()
    return {"success": True, "message": "排课任务取消中..."}


# ──────────────────────────────────────────────
#  辅助函数
# ──────────────────────────────────────────────

def _save_schedule_to_db(schedule_details: list, db: Session):
    """将排课结果保存到数据库"""
    # 先清空旧结果
    db.query(Schedule).delete()

    for item in schedule_details:
        s = Schedule(
            teaching_plan_id=item["teaching_plan_id"],
            classroom_id=item["classroom_id"],
            timeslot_id=item["timeslot_id"],
            week_type=item.get("week_type", 0),
            is_manual=False,
        )
        db.add(s)

    db.commit()


def _check_conflicts_for_schedule(schedule: Schedule, db: Session) -> list:
    """检查单条排课记录的冲突"""
    conflicts = []

    # 检查同一时间段的冲突
    same_time = db.query(Schedule).filter(
        Schedule.timeslot_id == schedule.timeslot_id,
        Schedule.id != schedule.id,
    ).all()

    for other in same_time:
        other_plan = other.teaching_plan
        my_plan = schedule.teaching_plan
        if not other_plan or not my_plan:
            continue

        if other_plan.teacher_id == my_plan.teacher_id:
            conflicts.append({"type": "teacher", "desc": f"教师冲突: 时间段{schedule.timeslot_id}"})
        if other_plan.class_id == my_plan.class_id:
            conflicts.append({"type": "class", "desc": f"班级冲突: 时间段{schedule.timeslot_id}"})
        if other.classroom_id and schedule.classroom_id and other.classroom_id == schedule.classroom_id:
            conflicts.append({"type": "room", "desc": f"教室冲突: 时间段{schedule.timeslot_id}"})

    return conflicts
