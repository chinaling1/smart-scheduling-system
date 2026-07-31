"""ORM 模型 — 课程、教师、教室、班级、教学计划、时间段、排课结果、约束规则"""

import json
from datetime import time
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text, ForeignKey,
    UniqueConstraint, Index,
)
from sqlalchemy.orm import relationship

from scheduling_system.models.database import Base


# ──────────────────────────────────────────────
#  基础实体
# ──────────────────────────────────────────────

class Teacher(Base):
    """教师表"""
    __tablename__ = "teachers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, comment="姓名")
    employee_id = Column(String(20), unique=True, nullable=True, comment="工号（可选）")
    department = Column(String(100), nullable=True, comment="所属院系")
    title = Column(String(50), nullable=True, comment="职称")
    subjects = Column(Text, nullable=True, comment="可授科目JSON数组，空表示不限")
    max_hours_per_day = Column(Integer, default=8, comment="每日最大课时")
    max_hours_per_week = Column(Integer, default=30, comment="每周最大课时")
    preferred_timeslots = Column(Text, nullable=True, comment="偏好时间段JSON")
    unavailable_timeslots = Column(Text, nullable=True, comment="不可用时间段JSON")
    unavailable_days = Column(Text, nullable=True, comment="不可排课星期JSON数组，如[1,3]表示周一周三不排")
    created_at = Column(String(30), nullable=True)

    teaching_plans = relationship("TeachingPlan", back_populates="teacher", cascade="all, delete-orphan")

    def get_preferred(self) -> list:
        return json.loads(self.preferred_timeslots) if self.preferred_timeslots else []

    def get_unavailable(self) -> list:
        return json.loads(self.unavailable_timeslots) if self.unavailable_timeslots else []

    def get_unavailable_days(self) -> list:
        return json.loads(self.unavailable_days) if self.unavailable_days else []

    def get_subjects(self) -> list:
        return json.loads(self.subjects) if self.subjects else []


class Course(Base):
    """课程表"""
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="课程名称")
    code = Column(String(30), unique=True, nullable=False, comment="课程代码")
    subject = Column(String(50), nullable=True, comment="所属学科，如 数学/计算机/外语")
    credit_hours = Column(Integer, default=2, comment="学分学时")
    course_type = Column(String(20), default="必修", comment="课程类型: 必修/选修/实验")
    color = Column(String(7), default="#4A90D9", comment="课表显示颜色")
    created_at = Column(String(30), nullable=True)

    teaching_plans = relationship("TeachingPlan", back_populates="course", cascade="all, delete-orphan")


class Classroom(Base):
    """教室表"""
    __tablename__ = "classrooms"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, comment="教室名称")
    building = Column(String(50), nullable=True, comment="楼栋")
    capacity = Column(Integer, default=60, comment="容纳人数")
    room_type = Column(String(20), default="普通", comment="类型: 普通/多媒体/实验室/机房")
    created_at = Column(String(30), nullable=True)

    schedules = relationship("Schedule", back_populates="classroom")


class SchoolClass(Base):
    """班级表"""
    __tablename__ = "classes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, comment="班级名称")
    grade = Column(String(20), nullable=True, comment="年级")
    student_count = Column(Integer, default=40, comment="学生人数")
    created_at = Column(String(30), nullable=True)

    teaching_plans = relationship("TeachingPlan", back_populates="school_class", cascade="all, delete-orphan")


# ──────────────────────────────────────────────
#  教学计划 & 时间段
# ──────────────────────────────────────────────

class TeachingPlan(Base):
    """教学计划 — 某教师给某班级上某课程的安排"""
    __tablename__ = "teaching_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("teachers.id", ondelete="CASCADE"), nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    weekly_hours = Column(Integer, default=2, comment="每周课时数")
    semester = Column(String(20), default="2025-2026-1", comment="学期")
    required_room_type = Column(String(20), nullable=True, comment="所需教室类型")
    consecutive = Column(Boolean, default=False, comment="是否要求连排")

    course = relationship("Course", back_populates="teaching_plans")
    teacher = relationship("Teacher", back_populates="teaching_plans")
    school_class = relationship("SchoolClass", back_populates="teaching_plans")
    schedules = relationship("Schedule", back_populates="teaching_plan", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_plan_semester", "semester"),
    )


class Timeslot(Base):
    """时间段表 — 每天每节课的时间定义"""
    __tablename__ = "timeslots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    day_of_week = Column(Integer, nullable=False, comment="星期几: 1=周一 ... 7=周日")
    period = Column(Integer, nullable=False, comment="第几节课: 1-12")
    start_time = Column(String(10), nullable=True, comment="开始时间 HH:MM")
    end_time = Column(String(10), nullable=True, comment="结束时间 HH:MM")
    is_morning = Column(Boolean, default=False, comment="是否上午")
    is_available = Column(Boolean, default=True, comment="是否可用")

    schedules = relationship("Schedule", back_populates="timeslot")

    __table_args__ = (
        UniqueConstraint("day_of_week", "period", name="uq_day_period"),
        Index("idx_timeslot_day", "day_of_week"),
    )


# ──────────────────────────────────────────────
#  排课结果
# ──────────────────────────────────────────────

class Schedule(Base):
    """排课结果 — 最终课表中每个时段的安排"""
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    teaching_plan_id = Column(Integer, ForeignKey("teaching_plans.id", ondelete="CASCADE"), nullable=False)
    classroom_id = Column(Integer, ForeignKey("classrooms.id", ondelete="SET NULL"), nullable=True)
    timeslot_id = Column(Integer, ForeignKey("timeslots.id", ondelete="CASCADE"), nullable=False)
    week_type = Column(Integer, default=0, comment="周次类型: 0=每周, 1=单周, 2=双周")
    is_manual = Column(Boolean, default=False, comment="是否手动调整")
    created_at = Column(String(30), nullable=True)

    teaching_plan = relationship("TeachingPlan", back_populates="schedules")
    classroom = relationship("Classroom", back_populates="schedules")
    timeslot = relationship("Timeslot", back_populates="schedules")
    # 通过 teaching_plan 反查 teacher / class / course
    teacher = relationship("Teacher", secondary="teaching_plans", primaryjoin="Schedule.teaching_plan_id==TeachingPlan.id", secondaryjoin="TeachingPlan.teacher_id==Teacher.id", viewonly=True)
    school_class = relationship("SchoolClass", secondary="teaching_plans", primaryjoin="Schedule.teaching_plan_id==TeachingPlan.id", secondaryjoin="TeachingPlan.class_id==SchoolClass.id", viewonly=True)

    __table_args__ = (
        Index("idx_schedule_timeslot", "timeslot_id"),
        Index("idx_schedule_plan", "teaching_plan_id"),
    )


# ──────────────────────────────────────────────
#  约束规则
# ──────────────────────────────────────────────

class ConstraintRule(Base):
    """约束规则表 — 用户自定义的排课约束"""
    __tablename__ = "constraint_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="规则名称")
    constraint_type = Column(String(30), nullable=False, comment="类型: hard/soft")
    entity_type = Column(String(30), nullable=True, comment="约束对象: teacher/class/room/course")
    entity_id = Column(Integer, nullable=True, comment="对象ID")
    rule_key = Column(String(50), nullable=False, comment="规则键名")
    rule_value = Column(Text, nullable=True, comment="规则值JSON")
    weight = Column(Float, default=1.0, comment="软约束权重")
    enabled = Column(Boolean, default=True, comment="是否启用")

    __table_args__ = (
        Index("idx_constraint_entity", "entity_type", "entity_id"),
    )
