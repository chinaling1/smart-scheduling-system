"""API 层测试"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from fastapi.testclient import TestClient
from scheduling_system.app import app
from scheduling_system.models.database import reset_db, init_db

client = TestClient(app)


def setup_module(module):
    """测试前重置数据库"""
    reset_db()


def test_health_check():
    """测试健康检查"""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_create_and_list_teachers():
    """测试教师创建和列表"""
    # 创建
    response = client.post("/api/teachers", json={
        "name": "测试教师",
        "employee_id": "TEST001",
        "department": "计算机系",
        "title": "教授",
        "max_hours_per_day": 6,
        "max_hours_per_week": 20,
    })
    assert response.status_code == 200
    teacher = response.json()
    assert teacher["name"] == "测试教师"
    assert teacher["id"] is not None

    # 列表
    response = client.get("/api/teachers")
    assert response.status_code == 200
    teachers = response.json()
    assert len(teachers) >= 1


def test_teacher_duplicate_employee_id():
    """测试重复工号"""
    client.post("/api/teachers", json={"name": "教师A", "employee_id": "DUP001"})
    response = client.post("/api/teachers", json={"name": "教师B", "employee_id": "DUP001"})
    assert response.status_code == 400


def test_update_teacher():
    """测试更新教师"""
    resp = client.post("/api/teachers", json={"name": "原姓名", "employee_id": "UPD001"})
    tid = resp.json()["id"]

    response = client.put(f"/api/teachers/{tid}", json={"name": "新姓名"})
    assert response.status_code == 200
    assert response.json()["name"] == "新姓名"


def test_delete_teacher():
    """测试删除教师"""
    resp = client.post("/api/teachers", json={"name": "待删除", "employee_id": "DEL001"})
    tid = resp.json()["id"]

    response = client.delete(f"/api/teachers/{tid}")
    assert response.status_code == 200

    # 确认已删除
    response = client.get(f"/api/teachers/{tid}")
    assert response.status_code == 404


def test_create_and_list_courses():
    """测试课程创建和列表"""
    response = client.post("/api/courses", json={
        "name": "测试课程",
        "code": "TEST101",
        "credit_hours": 3,
        "course_type": "必修",
    })
    assert response.status_code == 200
    course = response.json()
    assert course["code"] == "TEST101"

    response = client.get("/api/courses")
    assert response.status_code == 200
    assert len(response.json()) >= 1


def test_create_and_list_classrooms():
    """测试教室创建和列表"""
    response = client.post("/api/classrooms", json={
        "name": "测试教室A101",
        "building": "教学楼A",
        "capacity": 80,
        "room_type": "多媒体",
    })
    assert response.status_code == 200

    response = client.get("/api/classrooms")
    assert response.status_code == 200
    assert len(response.json()) >= 1


def test_create_and_list_classes():
    """测试班级创建和列表"""
    response = client.post("/api/classes", json={
        "name": "测试班级2301",
        "grade": "2023级",
        "student_count": 45,
    })
    assert response.status_code == 200

    response = client.get("/api/classes")
    assert response.status_code == 200
    assert len(response.json()) >= 1


def test_init_default_timeslots():
    """测试初始化默认时间段"""
    response = client.post("/api/timeslots/init-default")
    assert response.status_code == 200
    assert response.json()["success"] is True

    response = client.get("/api/timeslots")
    assert response.status_code == 200
    timeslots = response.json()
    assert len(timeslots) == 40  # 5天 * 8节


def test_create_teaching_plan():
    """测试创建教学计划"""
    # 先创建必要数据
    t = client.post("/api/teachers", json={"name": "计划教师", "employee_id": "PLAN001"}).json()
    c = client.post("/api/courses", json={"name": "计划课程", "code": "PLAN101"}).json()
    cls = client.post("/api/classes", json={"name": "计划班级", "student_count": 40}).json()

    response = client.post("/api/teaching-plans", json={
        "course_id": c["id"],
        "teacher_id": t["id"],
        "class_id": cls["id"],
        "weekly_hours": 3,
        "semester": "2025-2026-1",
    })
    assert response.status_code == 200
    plan = response.json()
    assert plan["weekly_hours"] == 3


def test_teaching_plan_invalid_references():
    """测试教学计划无效引用"""
    response = client.post("/api/teaching-plans", json={
        "course_id": 99999,
        "teacher_id": 99999,
        "class_id": 99999,
    })
    assert response.status_code == 400


def test_trigger_scheduling_without_data():
    """测试无数据时触发排课"""
    reset_db()
    response = client.post("/api/scheduling/trigger", json={
        "population_size": 10,
        "generations": 10,
    })
    assert response.status_code == 400


def test_full_scheduling_workflow():
    """测试完整排课工作流"""
    reset_db()

    # 初始化时间段
    client.post("/api/timeslots/init-default")

    # 创建教师
    t1 = client.post("/api/teachers", json={"name": "张老师", "employee_id": "FULL001", "max_hours_per_day": 6}).json()
    t2 = client.post("/api/teachers", json={"name": "李老师", "employee_id": "FULL002", "max_hours_per_day": 6}).json()

    # 创建课程
    c1 = client.post("/api/courses", json={"name": "数学", "code": "FULL101", "credit_hours": 4}).json()
    c2 = client.post("/api/courses", json={"name": "英语", "code": "FULL102", "credit_hours": 3}).json()

    # 创建班级
    cls = client.post("/api/classes", json={"name": "一班", "student_count": 40}).json()

    # 创建教室
    r1 = client.post("/api/classrooms", json={"name": "FULL-A101", "capacity": 60}).json()

    # 创建教学计划
    client.post("/api/teaching-plans", json={
        "course_id": c1["id"], "teacher_id": t1["id"], "class_id": cls["id"], "weekly_hours": 2,
    })
    client.post("/api/teaching-plans", json={
        "course_id": c2["id"], "teacher_id": t2["id"], "class_id": cls["id"], "weekly_hours": 2,
    })

    # 触发排课
    response = client.post("/api/scheduling/trigger", json={
        "population_size": 20,
        "generations": 30,
    })
    assert response.status_code == 200
    assert response.json()["success"] is True

    # 等待排课完成
    import time
    for _ in range(60):
        status = client.get("/api/scheduling/status").json()
        if status["status"] == "completed":
            break
        if status["status"] == "failed":
            assert False, f"排课失败: {status.get('error', '')}"
        time.sleep(0.5)

    # 获取结果
    response = client.get("/api/scheduling/result")
    assert response.status_code == 200
    result = response.json()
    assert result["success"] is True
    assert len(result["schedule"]) > 0

    # 获取课表
    response = client.get("/api/scheduling/timetable?view=class")
    assert response.status_code == 200
    assert len(response.json()["timetable"]) > 0
