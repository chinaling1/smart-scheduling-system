"""约束定义 — 硬约束（不冲突）和软约束（偏好、分布）"""

from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
from enum import Enum


class ConstraintType(Enum):
    """约束类型"""
    HARD = "hard"  # 硬约束：必须满足，违反则方案不可行
    SOFT = "soft"  # 软约束：尽量满足，违反则扣分


@dataclass
class ConstraintViolation:
    """约束违反记录"""
    constraint_name: str
    constraint_type: str  # "hard" / "soft"
    entity_type: str      # "teacher" / "class" / "room" / "course"
    entity_id: Optional[int]
    timeslot_id: int
    description: str
    penalty: float = 0.0


@dataclass
class SchedulingContext:
    """排课上下文 — 封装所有排课所需的静态数据"""
    teaching_plans: List[dict]          # 教学计划列表
    timeslots: List[dict]               # 可用时间段列表
    classrooms: List[dict]              # 教室列表
    teachers: Dict[int, dict]           # 教师ID -> 教师信息
    classes: Dict[int, dict]            # 班级ID -> 班级信息
    courses: Dict[int, dict]            # 课程ID -> 课程信息

    # 派生索引（加速查找）
    _teacher_unavailable: Dict[int, set] = field(default_factory=dict, init=False)
    _teacher_preferred: Dict[int, set] = field(default_factory=dict, init=False)
    _teacher_unavailable_days: Dict[int, set] = field(default_factory=dict, init=False)
    _teacher_subjects: Dict[int, set] = field(default_factory=dict, init=False)
    _room_by_type: Dict[str, List[int]] = field(default_factory=dict, init=False)

    def __post_init__(self):
        self._build_indexes()

    def _build_indexes(self):
        """构建查找索引"""
        for tid, teacher in self.teachers.items():
            self._teacher_unavailable[tid] = set(teacher.get("unavailable_timeslots", []))
            self._teacher_preferred[tid] = set(teacher.get("preferred_timeslots", []))
            self._teacher_unavailable_days[tid] = set(teacher.get("unavailable_days", []))
            self._teacher_subjects[tid] = set(teacher.get("subjects", []))

        for room in self.classrooms:
            rtype = room.get("room_type", "普通")
            self._room_by_type.setdefault(rtype, []).append(room["id"])

    def is_teacher_available(self, teacher_id: int, timeslot_id: int) -> bool:
        """教师在该时间段是否可用"""
        return timeslot_id not in self._teacher_unavailable.get(teacher_id, set())

    def is_teacher_available_on_day(self, teacher_id: int, day_of_week: int) -> bool:
        """教师在该星期是否可排课"""
        return day_of_week not in self._teacher_unavailable_days.get(teacher_id, set())

    def is_teacher_preferred(self, teacher_id: int, timeslot_id: int) -> bool:
        """教师在该时间段是否偏好"""
        return timeslot_id in self._teacher_preferred.get(teacher_id, set())

    def is_teacher_qualified(self, teacher_id: int, course_id: int) -> bool:
        """教师是否有资格教授该课程（科目匹配）

        如果教师未设置科目限制，则默认有资格。
        如果教师设置了科目，则课程的 subject 必须在教师科目列表中。
        """
        subjects = self._teacher_subjects.get(teacher_id, set())
        if not subjects:
            return True  # 未设置科目限制，默认有资格
        course = self.courses.get(course_id, {})
        course_subject = course.get("subject", "")
        if not course_subject:
            # 课程未设置学科，尝试用课程名称匹配
            course_name = course.get("name", "")
            return any(s in course_name or course_name in s for s in subjects)
        return course_subject in subjects

    def get_rooms_by_type(self, room_type: str) -> List[int]:
        """按类型获取教室列表"""
        return self._room_by_type.get(room_type, [])


class ConstraintChecker:
    """约束检查器 — 评估排课方案的约束违反情况"""

    # 硬约束惩罚值（极大，确保不可行方案被淘汰）
    HARD_PENALTY = 1000.0

    # 软约束惩罚值
    SOFT_PENALTIES = {
        "teacher_preference": 10.0,      # 教师时间偏好
        "course_distribution": 8.0,      # 课程分布不均
        "morning_balance": 5.0,          # 上午/下午不均衡
        "consecutive_violation": 6.0,    # 连排要求未满足
        "daily_overload": 7.0,           # 单日课时超限
    }

    def __init__(self, context: SchedulingContext):
        self.ctx = context

    def check_hard_constraints(self, schedule: List[Tuple[int, int, int]]) -> List[ConstraintViolation]:
        """检查硬约束

        Args:
            schedule: 排课方案，每个元素为 (teaching_plan_id, timeslot_id, classroom_id)

        Returns:
            违反列表
        """
        violations = []

        # 构建占用索引
        teacher_occupancy = {}   # (teacher_id, timeslot_id) -> count
        class_occupancy = {}     # (class_id, timeslot_id) -> count
        room_occupancy = {}      # (classroom_id, timeslot_id) -> count
        plan_timeslots = {}      # teaching_plan_id -> list of timeslot_id

        # 时间段 -> 星期映射
        ts_day_map = {ts["id"]: ts.get("day_of_week", 0) for ts in self.ctx.timeslots}

        for plan_id, ts_id, room_id in schedule:
            plan = self._find_plan(plan_id)
            if not plan:
                continue

            teacher_id = plan["teacher_id"]
            class_id = plan["class_id"]
            course_id = plan["course_id"]

            # 1. 教师冲突检查
            key = (teacher_id, ts_id)
            teacher_occupancy[key] = teacher_occupancy.get(key, 0) + 1
            if teacher_occupancy[key] > 1:
                violations.append(ConstraintViolation(
                    constraint_name="teacher_conflict",
                    constraint_type="hard",
                    entity_type="teacher",
                    entity_id=teacher_id,
                    timeslot_id=ts_id,
                    description=f"教师{teacher_id}在时间段{ts_id}有冲突",
                    penalty=self.HARD_PENALTY,
                ))

            # 2. 班级冲突检查
            key = (class_id, ts_id)
            class_occupancy[key] = class_occupancy.get(key, 0) + 1
            if class_occupancy[key] > 1:
                violations.append(ConstraintViolation(
                    constraint_name="class_conflict",
                    constraint_type="hard",
                    entity_type="class",
                    entity_id=class_id,
                    timeslot_id=ts_id,
                    description=f"班级{class_id}在时间段{ts_id}有冲突",
                    penalty=self.HARD_PENALTY,
                ))

            # 3. 教室冲突检查
            if room_id is not None:
                key = (room_id, ts_id)
                room_occupancy[key] = room_occupancy.get(key, 0) + 1
                if room_occupancy[key] > 1:
                    violations.append(ConstraintViolation(
                        constraint_name="room_conflict",
                        constraint_type="hard",
                        entity_type="room",
                        entity_id=room_id,
                        timeslot_id=ts_id,
                        description=f"教室{room_id}在时间段{ts_id}有冲突",
                        penalty=self.HARD_PENALTY,
                    ))

            # 4. 教师可用性检查（时间段级别）
            if not self.ctx.is_teacher_available(teacher_id, ts_id):
                violations.append(ConstraintViolation(
                    constraint_name="teacher_unavailable",
                    constraint_type="hard",
                    entity_type="teacher",
                    entity_id=teacher_id,
                    timeslot_id=ts_id,
                    description=f"教师{teacher_id}在时间段{ts_id}不可用",
                    penalty=self.HARD_PENALTY,
                ))

            # 4b. 教师不可排课星期检查
            day_of_week = ts_day_map.get(ts_id, 0)
            if day_of_week and not self.ctx.is_teacher_available_on_day(teacher_id, day_of_week):
                violations.append(ConstraintViolation(
                    constraint_name="teacher_unavailable_day",
                    constraint_type="hard",
                    entity_type="teacher",
                    entity_id=teacher_id,
                    timeslot_id=ts_id,
                    description=f"教师{teacher_id}在星期{day_of_week}不排课",
                    penalty=self.HARD_PENALTY,
                ))

            # 4c. 教师科目资质检查
            if not self.ctx.is_teacher_qualified(teacher_id, course_id):
                violations.append(ConstraintViolation(
                    constraint_name="teacher_not_qualified",
                    constraint_type="hard",
                    entity_type="teacher",
                    entity_id=teacher_id,
                    timeslot_id=ts_id,
                    description=f"教师{teacher_id}无资格教授课程{course_id}（科目不匹配）",
                    penalty=self.HARD_PENALTY,
                ))

            # 5. 教室类型检查
            required_type = plan.get("required_room_type")
            if required_type and room_id is not None:
                room = self._find_room(room_id)
                if room and room.get("room_type") != required_type:
                    violations.append(ConstraintViolation(
                        constraint_name="room_type_mismatch",
                        constraint_type="hard",
                        entity_type="room",
                        entity_id=room_id,
                        timeslot_id=ts_id,
                        description=f"教室{room_id}类型不匹配，需要{required_type}",
                        penalty=self.HARD_PENALTY,
                    ))

            # 6. 教室容量检查
            if room_id is not None:
                room = self._find_room(room_id)
                cls = self.ctx.classes.get(class_id)
                if room and cls:
                    if room.get("capacity", 0) < cls.get("student_count", 0):
                        violations.append(ConstraintViolation(
                            constraint_name="room_capacity",
                            constraint_type="hard",
                            entity_type="room",
                            entity_id=room_id,
                            timeslot_id=ts_id,
                            description=f"教室{room_id}容量不足",
                            penalty=self.HARD_PENALTY,
                        ))

            # 记录计划的时间段
            plan_timeslots.setdefault(plan_id, []).append(ts_id)

        return violations

    def check_soft_constraints(self, schedule: List[Tuple[int, int, int]]) -> List[ConstraintViolation]:
        """检查软约束"""
        violations = []

        # 按计划分组
        plan_timeslots = {}
        for plan_id, ts_id, room_id in schedule:
            plan_timeslots.setdefault(plan_id, []).append((ts_id, room_id))

        # 1. 教师时间偏好
        for plan_id, entries in plan_timeslots.items():
            plan = self._find_plan(plan_id)
            if not plan:
                continue
            teacher_id = plan["teacher_id"]
            for ts_id, _ in entries:
                if not self.ctx.is_teacher_preferred(teacher_id, ts_id):
                    violations.append(ConstraintViolation(
                        constraint_name="teacher_preference",
                        constraint_type="soft",
                        entity_type="teacher",
                        entity_id=teacher_id,
                        timeslot_id=ts_id,
                        description=f"教师{teacher_id}对时间段{ts_id}无偏好",
                        penalty=self.SOFT_PENALTIES["teacher_preference"],
                    ))

        # 2. 课程分布 — 同一计划不应集中在同一天
        ts_map = {ts["id"]: ts for ts in self.ctx.timeslots}
        for plan_id, entries in plan_timeslots.items():
            days = [ts_map[ts_id]["day_of_week"] for ts_id, _ in entries if ts_id in ts_map]
            if days:
                day_counts = {}
                for d in days:
                    day_counts[d] = day_counts.get(d, 0) + 1
                max_per_day = max(day_counts.values())
                weekly_hours = self._find_plan(plan_id).get("weekly_hours", 2) if self._find_plan(plan_id) else 2
                if max_per_day > 1 and weekly_hours > 2:
                    violations.append(ConstraintViolation(
                        constraint_name="course_distribution",
                        constraint_type="soft",
                        entity_type="course",
                        entity_id=None,
                        timeslot_id=0,
                        description=f"计划{plan_id}课程集中在同一天",
                        penalty=self.SOFT_PENALTIES["course_distribution"],
                    ))

        # 3. 教师每日课时超限
        teacher_daily = {}  # (teacher_id, day) -> count
        for plan_id, entries in plan_timeslots.items():
            plan = self._find_plan(plan_id)
            if not plan:
                continue
            teacher_id = plan["teacher_id"]
            for ts_id, _ in entries:
                if ts_id in ts_map:
                    day = ts_map[ts_id]["day_of_week"]
                    key = (teacher_id, day)
                    teacher_daily[key] = teacher_daily.get(key, 0) + 1

        for (teacher_id, day), count in teacher_daily.items():
            teacher = self.ctx.teachers.get(teacher_id, {})
            max_hours = teacher.get("max_hours_per_day", 8)
            if count > max_hours:
                violations.append(ConstraintViolation(
                    constraint_name="daily_overload",
                    constraint_type="soft",
                    entity_type="teacher",
                    entity_id=teacher_id,
                    timeslot_id=0,
                    description=f"教师{teacher_id}在第{day}天课时{count}超过上限{max_hours}",
                    penalty=self.SOFT_PENALTIES["daily_overload"],
                ))

        return violations

    def calculate_fitness(self, schedule: List[Tuple[int, int, int]]) -> float:
        """计算适应度（越高越好，0为最优）

        适应度 = 总惩罚值的负数
        """
        hard_violations = self.check_hard_constraints(schedule)
        soft_violations = self.check_soft_constraints(schedule)

        total_penalty = sum(v.penalty for v in hard_violations) + sum(v.penalty for v in soft_violations)
        return -total_penalty

    def get_violation_report(self, schedule: List[Tuple[int, int, int]]) -> dict:
        """获取详细的约束违反报告"""
        hard = self.check_hard_constraints(schedule)
        soft = self.check_soft_constraints(schedule)

        return {
            "hard_violations": len(hard),
            "soft_violations": len(soft),
            "total_penalty": sum(v.penalty for v in hard) + sum(v.penalty for v in soft),
            "is_feasible": len(hard) == 0,
            "details": {
                "hard": [{"name": v.constraint_name, "desc": v.description, "penalty": v.penalty} for v in hard],
                "soft": [{"name": v.constraint_name, "desc": v.description, "penalty": v.penalty} for v in soft],
            },
        }

    def _find_plan(self, plan_id: int) -> Optional[dict]:
        """查找教学计划"""
        for plan in self.ctx.teaching_plans:
            if plan["id"] == plan_id:
                return plan
        return None

    def _find_room(self, room_id: int) -> Optional[dict]:
        """查找教室"""
        for room in self.ctx.classrooms:
            if room["id"] == room_id:
                return room
        return None
