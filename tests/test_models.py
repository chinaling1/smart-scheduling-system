"""数据模型层测试"""

import os
import sys
import tempfile
from pathlib import Path

# 将 src 加入路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def test_init_db_creates_tables():
    """测试初始化数据库能创建所有表"""
    from scheduling_system.models.database import Base, engine, init_db
    from scheduling_system.models.schemas import (
        Teacher, Course, Classroom, SchoolClass,
        TeachingPlan, Timeslot, Schedule, ConstraintRule,
    )

    init_db()

    # 检查所有表是否已创建
    table_names = set(Base.metadata.tables.keys())
    expected = {
        "teachers", "courses", "classrooms", "classes",
        "teaching_plans", "timeslots", "schedules", "constraint_rules",
    }
    assert expected.issubset(table_names), f"缺少表: {expected - table_names}"


def test_create_teacher():
    """测试创建教师记录"""
    from scheduling_system.models import init_db, get_session, Teacher

    init_db()
    session = get_session()
    try:
        teacher = Teacher(
            name="张老师",
            employee_id="T001",
            department="计算机系",
            title="教授",
            max_hours_per_day=6,
            max_hours_per_week=20,
        )
        session.add(teacher)
        session.commit()

        assert teacher.id is not None
        assert teacher.name == "张老师"
        assert teacher.employee_id == "T001"

        # 查询验证
        found = session.query(Teacher).filter_by(employee_id="T001").first()
        assert found is not None
        assert found.name == "张老师"
    finally:
        session.query(Teacher).delete()
        session.commit()
        session.close()


def test_create_course():
    """测试创建课程记录"""
    from scheduling_system.models import init_db, get_session, Course

    init_db()
    session = get_session()
    try:
        course = Course(name="高等数学", code="MATH101", credit_hours=4, course_type="必修")
        session.add(course)
        session.commit()

        assert course.id is not None
        assert course.code == "MATH101"
    finally:
        session.query(Course).delete()
        session.commit()
        session.close()


def test_teaching_plan_relationship():
    """测试教学计划关联关系"""
    from scheduling_system.models import init_db, get_session, Teacher, Course, SchoolClass, TeachingPlan

    init_db()
    session = get_session()
    try:
        teacher = Teacher(name="李老师", employee_id="T002")
        course = Course(name="Python编程", code="CS101")
        cls = SchoolClass(name="计算机2301", grade="2023级", student_count=45)

        session.add_all([teacher, course, cls])
        session.commit()

        plan = TeachingPlan(
            course_id=course.id,
            teacher_id=teacher.id,
            class_id=cls.id,
            weekly_hours=3,
            semester="2025-2026-1",
        )
        session.add(plan)
        session.commit()

        # 验证关联关系
        assert plan.course.name == "Python编程"
        assert plan.teacher.name == "李老师"
        assert plan.school_class.name == "计算机2301"
    finally:
        session.query(TeachingPlan).delete()
        session.query(Teacher).delete()
        session.query(Course).delete()
        session.query(SchoolClass).delete()
        session.commit()
        session.close()


def test_timeslot_unique_constraint():
    """测试时间段唯一约束"""
    from scheduling_system.models import init_db, get_session, Timeslot
    from sqlalchemy.exc import IntegrityError

    init_db()
    session = get_session()
    try:
        # 使用周六避免与默认时间段冲突
        ts1 = Timeslot(day_of_week=6, period=1, start_time="08:00", end_time="08:45", is_morning=True)
        session.add(ts1)
        session.commit()

        # 重复插入应报错
        ts2 = Timeslot(day_of_week=6, period=1)
        session.add(ts2)
        try:
            session.commit()
            assert False, "应触发唯一约束异常"
        except IntegrityError:
            session.rollback()
    finally:
        session.query(Timeslot).filter(Timeslot.day_of_week == 6).delete()
        session.commit()
        session.close()


def test_cascade_delete():
    """测试级联删除"""
    from scheduling_system.models import init_db, get_session, Teacher, Course, SchoolClass, TeachingPlan

    init_db()
    session = get_session()
    try:
        teacher = Teacher(name="王老师", employee_id="T003")
        course = Course(name="数据库", code="DB101")
        cls = SchoolClass(name="软件2301", grade="2023级")
        session.add_all([teacher, course, cls])
        session.commit()

        plan = TeachingPlan(course_id=course.id, teacher_id=teacher.id, class_id=cls.id)
        session.add(plan)
        session.commit()
        plan_id = plan.id

        # 删除教师应级联删除教学计划
        session.delete(teacher)
        session.commit()

        deleted = session.query(TeachingPlan).filter_by(id=plan_id).first()
        assert deleted is None, "级联删除失败"
    finally:
        session.query(TeachingPlan).delete()
        session.query(Course).delete()
        session.query(SchoolClass).delete()
        session.query(Teacher).delete()
        session.commit()
        session.close()
