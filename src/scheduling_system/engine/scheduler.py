"""排课调度器 — 整合约束和算法，提供排课任务接口"""

import time
import threading
from typing import List, Dict, Optional, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum

from scheduling_system.engine.constraints import SchedulingContext, ConstraintChecker
from scheduling_system.engine.genetic import GeneticScheduler, GeneticConfig, Chromosome


class TaskStatus(Enum):
    """排课任务状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class SchedulingResult:
    """排课结果"""
    status: TaskStatus
    schedule: List[dict] = field(default_factory=list)  # 排课结果列表
    fitness: float = 0.0
    violations: dict = field(default_factory=dict)
    stats: dict = field(default_factory=dict)
    error: str = ""
    started_at: str = ""
    completed_at: str = ""


class SchedulerService:
    """排课调度服务 — 单例模式管理排课任务"""

    def __init__(self):
        self._task: Optional[SchedulingResult] = None
        self._thread: Optional[threading.Thread] = None
        self._progress: float = 0.0
        self._cancel_flag = threading.Event()

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def progress(self) -> float:
        return self._progress

    @property
    def current_result(self) -> Optional[SchedulingResult]:
        return self._task

    def trigger(
        self,
        context: SchedulingContext,
        config: GeneticConfig = None,
        on_complete: Callable = None,
    ) -> str:
        """触发排课任务（异步执行）

        Args:
            context: 排课上下文
            config: 遗传算法配置
            on_complete: 完成回调

        Returns:
            任务ID
        """
        if self.is_running:
            raise RuntimeError("已有排课任务正在运行")

        task_id = f"sched_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        self._cancel_flag.clear()
        self._progress = 0.0
        self._task = SchedulingResult(
            status=TaskStatus.PENDING,
            started_at=datetime.now().isoformat(),
        )

        def _run():
            try:
                self._task.status = TaskStatus.RUNNING

                scheduler = GeneticScheduler(context, config)

                def on_progress(gen, best, avg):
                    if self._cancel_flag.is_set():
                        raise InterruptedError("用户取消")
                    total = config.generations if config else 200
                    self._progress = min(gen / total, 1.0) * 100

                chromosome, fitness, stats = scheduler.run(on_progress=on_progress)

                # 构建排课结果详情
                schedule_details = self._build_schedule_details(chromosome, context)

                # 检查约束违反
                checker = ConstraintChecker(context)
                violations = checker.get_violation_report(chromosome)

                self._task.status = TaskStatus.COMPLETED
                self._task.schedule = schedule_details
                self._task.fitness = fitness
                self._task.violations = violations
                self._task.stats = stats
                self._task.completed_at = datetime.now().isoformat()
                self._progress = 100.0

                if on_complete:
                    on_complete(self._task)

            except InterruptedError:
                self._task.status = TaskStatus.CANCELLED
                self._task.completed_at = datetime.now().isoformat()
            except Exception as e:
                self._task.status = TaskStatus.FAILED
                self._task.error = str(e)
                self._task.completed_at = datetime.now().isoformat()

        self._thread = threading.Thread(target=_run, daemon=True)
        self._thread.start()
        return task_id

    def cancel(self):
        """取消当前排课任务"""
        self._cancel_flag.set()

    def get_status(self) -> dict:
        """获取当前任务状态"""
        if not self._task:
            return {"status": "idle", "progress": 0}

        return {
            "status": self._task.status.value,
            "progress": self._progress,
            "fitness": self._task.fitness,
            "started_at": self._task.started_at,
            "completed_at": self._task.completed_at,
            "error": self._task.error,
            "hard_violations": self._task.violations.get("hard_violations", 0) if self._task.violations else 0,
            "soft_violations": self._task.violations.get("soft_violations", 0) if self._task.violations else 0,
        }

    def get_result(self) -> Optional[SchedulingResult]:
        """获取排课结果（仅在完成后有效）"""
        if self._task and self._task.status == TaskStatus.COMPLETED:
            return self._task
        return None

    def _build_schedule_details(
        self,
        chromosome: Chromosome,
        context: SchedulingContext,
    ) -> List[dict]:
        """将染色体转换为详细的排课结果"""
        # 构建查找映射
        plan_map = {p["id"]: p for p in context.teaching_plans}
        ts_map = {t["id"]: t for t in context.timeslots}
        room_map = {r["id"]: r for r in context.classrooms}
        teacher_map = context.teachers
        class_map = context.classes
        course_map = context.courses

        details = []
        for plan_id, ts_id, room_id in chromosome:
            plan = plan_map.get(plan_id, {})
            ts = ts_map.get(ts_id, {})
            room = room_map.get(room_id, {})
            teacher = teacher_map.get(plan.get("teacher_id"), {})
            cls = class_map.get(plan.get("class_id"), {})
            course = course_map.get(plan.get("course_id"), {})

            details.append({
                "teaching_plan_id": plan_id,
                "timeslot_id": ts_id,
                "classroom_id": room_id,
                "day_of_week": ts.get("day_of_week", 0),
                "period": ts.get("period", 0),
                "start_time": ts.get("start_time", ""),
                "end_time": ts.get("end_time", ""),
                "teacher_name": teacher.get("name", ""),
                "class_name": cls.get("name", ""),
                "course_name": course.get("name", ""),
                "course_color": course.get("color", "#4A90D9"),
                "classroom_name": room.get("name", ""),
                "week_type": 0,
            })

        return details


# 全局调度器实例
scheduler_service = SchedulerService()


def build_context_from_db(db_session) -> SchedulingContext:
    """从数据库会话构建排课上下文"""
    from scheduling_system.models.schemas import (
        Teacher, Course, Classroom, SchoolClass, TeachingPlan, Timeslot,
    )

    plans = db_session.query(TeachingPlan).all()
    timeslots = db_session.query(Timeslot).filter(Timeslot.is_available == True).all()
    classrooms = db_session.query(Classroom).all()
    teachers = db_session.query(Teacher).all()
    classes = db_session.query(SchoolClass).all()
    courses = db_session.query(Course).all()

    return SchedulingContext(
        teaching_plans=[
            {
                "id": p.id,
                "course_id": p.course_id,
                "teacher_id": p.teacher_id,
                "class_id": p.class_id,
                "weekly_hours": p.weekly_hours,
                "semester": p.semester,
                "required_room_type": p.required_room_type,
                "consecutive": p.consecutive,
            }
            for p in plans
        ],
        timeslots=[
            {
                "id": t.id,
                "day_of_week": t.day_of_week,
                "period": t.period,
                "start_time": t.start_time,
                "end_time": t.end_time,
                "is_morning": t.is_morning,
                "is_available": t.is_available,
            }
            for t in timeslots
        ],
        classrooms=[
            {
                "id": r.id,
                "name": r.name,
                "capacity": r.capacity,
                "room_type": r.room_type,
            }
            for r in classrooms
        ],
        teachers={
            t.id: {
                "id": t.id,
                "name": t.name,
                "max_hours_per_day": t.max_hours_per_day,
                "max_hours_per_week": t.max_hours_per_week,
                "preferred_timeslots": t.get_preferred(),
                "unavailable_timeslots": t.get_unavailable(),
                "unavailable_days": t.get_unavailable_days(),
                "subjects": t.get_subjects(),
            }
            for t in teachers
        },
        classes={
            c.id: {
                "id": c.id,
                "name": c.name,
                "student_count": c.student_count,
            }
            for c in classes
        },
        courses={
            c.id: {
                "id": c.id,
                "name": c.name,
                "code": c.code,
                "subject": c.subject,
                "color": c.color,
            }
            for c in courses
        },
    )
