"""排课算法引擎测试"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from scheduling_system.engine.constraints import (
    SchedulingContext, ConstraintChecker, ConstraintViolation,
)
from scheduling_system.engine.genetic import (
    GeneticScheduler, GeneticConfig,
)
from scheduling_system.engine.scheduler import SchedulerService


def _make_test_context():
    """构建测试用排课上下文"""
    return SchedulingContext(
        teaching_plans=[
            {"id": 1, "course_id": 101, "teacher_id": 201, "class_id": 301, "weekly_hours": 2, "semester": "2025-2026-1", "required_room_type": None, "consecutive": False},
            {"id": 2, "course_id": 102, "teacher_id": 202, "class_id": 301, "weekly_hours": 3, "semester": "2025-2026-1", "required_room_type": None, "consecutive": False},
            {"id": 3, "course_id": 103, "teacher_id": 201, "class_id": 302, "weekly_hours": 2, "semester": "2025-2026-1", "required_room_type": "多媒体", "consecutive": False},
        ],
        timeslots=[
            {"id": 1, "day_of_week": 1, "period": 1, "start_time": "08:00", "end_time": "08:45", "is_morning": True, "is_available": True},
            {"id": 2, "day_of_week": 1, "period": 2, "start_time": "08:55", "end_time": "09:40", "is_morning": True, "is_available": True},
            {"id": 3, "day_of_week": 1, "period": 3, "start_time": "10:00", "end_time": "10:45", "is_morning": True, "is_available": True},
            {"id": 4, "day_of_week": 2, "period": 1, "start_time": "08:00", "end_time": "08:45", "is_morning": True, "is_available": True},
            {"id": 5, "day_of_week": 2, "period": 2, "start_time": "08:55", "end_time": "09:40", "is_morning": True, "is_available": True},
            {"id": 6, "day_of_week": 3, "period": 1, "start_time": "08:00", "end_time": "08:45", "is_morning": True, "is_available": True},
            {"id": 7, "day_of_week": 3, "period": 2, "start_time": "08:55", "end_time": "09:40", "is_morning": True, "is_available": True},
        ],
        classrooms=[
            {"id": 1, "name": "A101", "capacity": 60, "room_type": "普通"},
            {"id": 2, "name": "B201", "capacity": 120, "room_type": "多媒体"},
            {"id": 3, "name": "C301", "capacity": 40, "room_type": "实验室"},
        ],
        teachers={
            201: {"id": 201, "name": "张老师", "preferred_timeslots": [1, 2, 4], "unavailable_timeslots": [6]},
            202: {"id": 202, "name": "李老师", "preferred_timeslots": [3, 5, 7], "unavailable_timeslots": []},
        },
        classes={
            301: {"id": 301, "name": "计算机2301", "student_count": 45},
            302: {"id": 302, "name": "计算机2302", "student_count": 50},
        },
        courses={
            101: {"id": 101, "name": "高等数学", "code": "MATH101", "color": "#4A90D9"},
            102: {"id": 102, "name": "Python编程", "code": "CS101", "color": "#50C878"},
            103: {"id": 103, "name": "数据结构", "code": "CS201", "color": "#FF6B6B"},
        },
    )


# ──────────────────────────────────────────────
#  约束检查测试
# ──────────────────────────────────────────────

def test_teacher_conflict_detection():
    """测试教师冲突检测"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # 教师201在时间段1同时给两个班上课 -> 冲突
    schedule = [(1, 1, 1), (3, 1, 2)]  # plan1和plan3都是teacher201
    violations = checker.check_hard_constraints(schedule)
    teacher_conflicts = [v for v in violations if v.constraint_name == "teacher_conflict"]
    assert len(teacher_conflicts) > 0, "应检测到教师冲突"


def test_class_conflict_detection():
    """测试班级冲突检测"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # 班级301在时间段1同时有plan1和plan2 -> 冲突
    schedule = [(1, 1, 1), (2, 1, 2)]
    violations = checker.check_hard_constraints(schedule)
    class_conflicts = [v for v in violations if v.constraint_name == "class_conflict"]
    assert len(class_conflicts) > 0, "应检测到班级冲突"


def test_room_conflict_detection():
    """测试教室冲突检测"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # 同一教室同一时间段两个课 -> 冲突
    schedule = [(1, 1, 1), (2, 1, 1)]  # 同一教室1，同一时间段1
    violations = checker.check_hard_constraints(schedule)
    room_conflicts = [v for v in violations if v.constraint_name == "room_conflict"]
    assert len(room_conflicts) > 0, "应检测到教室冲突"


def test_teacher_unavailable_detection():
    """测试教师不可用时间检测"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # 教师201在时间段6不可用
    schedule = [(3, 6, 2)]  # plan3是teacher201，时间段6
    violations = checker.check_hard_constraints(schedule)
    unavailable = [v for v in violations if v.constraint_name == "teacher_unavailable"]
    assert len(unavailable) > 0, "应检测到教师不可用时间"


def test_room_type_mismatch():
    """测试教室类型不匹配"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # plan3需要多媒体教室，但分配了普通教室
    schedule = [(3, 4, 1)]  # room1是普通教室
    violations = checker.check_hard_constraints(schedule)
    mismatches = [v for v in violations if v.constraint_name == "room_type_mismatch"]
    assert len(mismatches) > 0, "应检测到教室类型不匹配"


def test_room_capacity_check():
    """测试教室容量检查"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # 班级302有50人，教室3只有40个座位
    schedule = [(3, 4, 3)]
    violations = checker.check_hard_constraints(schedule)
    capacity = [v for v in violations if v.constraint_name == "room_capacity"]
    assert len(capacity) > 0, "应检测到教室容量不足"


def test_no_conflict_schedule():
    """测试无冲突排课方案"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # 无冲突方案：不同教师、不同班级、不同教室、不同时间段
    schedule = [(1, 1, 1), (2, 3, 2), (3, 4, 2)]
    violations = checker.check_hard_constraints(schedule)
    assert len(violations) == 0, f"不应有硬约束违反，但有: {violations}"


def test_course_weekly_limit():
    """测试同一班级同一课程每周不超过10节"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # plan1 是 course 101, class 301，创建11条记录超过10节上限
    schedule = [(1, i % 7 + 1, 1) for i in range(11)]
    violations = checker.check_hard_constraints(schedule)
    limit_violations = [v for v in violations if v.constraint_name == "course_weekly_limit"]
    assert len(limit_violations) > 0, "应检测到课程周课时超限"


def test_course_weekly_limit_not_exceeded():
    """测试同一班级同一课程每周不超过10节 - 未超限不应报错"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # plan1 是 course 101, class 301，创建10条记录（刚好不超限）
    schedule = [(1, i % 7 + 1, 1) for i in range(10)]
    violations = checker.check_hard_constraints(schedule)
    limit_violations = [v for v in violations if v.constraint_name == "course_weekly_limit"]
    assert len(limit_violations) == 0, "10节不应触发超限约束"


def test_fitness_calculation():
    """测试适应度计算"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    # 无冲突方案的适应度应高于有冲突的
    good_schedule = [(1, 1, 1), (2, 3, 2), (3, 4, 2)]
    bad_schedule = [(1, 1, 1), (3, 1, 2)]  # 教师冲突

    good_fitness = checker.calculate_fitness(good_schedule)
    bad_fitness = checker.calculate_fitness(bad_schedule)

    assert good_fitness > bad_fitness, "无冲突方案适应度应更高"


def test_violation_report():
    """测试违反报告"""
    ctx = _make_test_context()
    checker = ConstraintChecker(ctx)

    schedule = [(1, 1, 1), (3, 1, 2)]  # 教师冲突
    report = checker.get_violation_report(schedule)

    assert "hard_violations" in report
    assert "soft_violations" in report
    assert "is_feasible" in report
    assert report["is_feasible"] == False
    assert report["hard_violations"] > 0


# ──────────────────────────────────────────────
#  遗传算法测试
# ──────────────────────────────────────────────

def test_genetic_algorithm_runs():
    """测试遗传算法能正常运行"""
    ctx = _make_test_context()
    config = GeneticConfig(
        population_size=20,
        generations=30,
        crossover_rate=0.8,
        mutation_rate=0.15,
        elite_count=2,
    )
    scheduler = GeneticScheduler(ctx, config)

    chromosome, fitness, stats = scheduler.run()

    assert len(chromosome) > 0, "应生成排课方案"
    assert "generations_run" in stats
    assert stats["generations_run"] > 0


def test_genetic_algorithm_improves_fitness():
    """测试遗传算法能改善适应度"""
    ctx = _make_test_context()
    config = GeneticConfig(
        population_size=30,
        generations=50,
        crossover_rate=0.8,
        mutation_rate=0.1,
        elite_count=3,
    )
    scheduler = GeneticScheduler(ctx, config)

    chromosome, fitness, stats = scheduler.run()

    # 检查适应度是否有改善趋势
    if len(stats["history"]) >= 2:
        first_best = stats["history"][0]["best"]
        last_best = stats["history"][-1]["best"]
        assert last_best >= first_best, "适应度应随迭代改善或保持"


def test_genetic_algorithm_progress_callback():
    """测试进度回调"""
    ctx = _make_test_context()
    config = GeneticConfig(population_size=10, generations=15)
    scheduler = GeneticScheduler(ctx, config)

    progress_log = []
    def on_progress(gen, best, avg):
        progress_log.append((gen, best, avg))

    scheduler.run(on_progress=on_progress)

    assert len(progress_log) > 0, "应收到进度回调"


# ──────────────────────────────────────────────
#  调度服务测试
# ──────────────────────────────────────────────

def test_scheduler_service_trigger():
    """测试调度服务触发"""
    import time
    ctx = _make_test_context()
    config = GeneticConfig(population_size=10, generations=20)
    service = SchedulerService()

    task_id = service.trigger(ctx, config)
    assert task_id is not None

    # 等待完成（算法可能很快完成）
    timeout = 30
    while service.is_running and timeout > 0:
        time.sleep(0.2)
        timeout -= 1

    assert not service.is_running, "排课应在超时前完成"

    result = service.get_result()
    assert result is not None, "应获取到排课结果"
    assert len(result.schedule) > 0, "排课结果不应为空"


def test_scheduler_service_status():
    """测试调度服务状态查询"""
    import time
    ctx = _make_test_context()
    config = GeneticConfig(population_size=10, generations=10)
    service = SchedulerService()

    # 触发前
    status = service.get_status()
    assert status["status"] == "idle"

    service.trigger(ctx, config)

    # 等待完成（算法可能很快完成，status可能直接跳到completed）
    timeout = 30
    while service.is_running and timeout > 0:
        time.sleep(0.2)
        timeout -= 1

    status = service.get_status()
    assert status["status"] == "completed", f"最终状态应为completed，实际为{status['status']}"
