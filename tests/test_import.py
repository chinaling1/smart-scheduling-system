"""智能导入功能测试"""

import sys
import io
import csv
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from scheduling_system.models.database import reset_db, get_session
from scheduling_system.api.smart_import import smart_import, generate_template, load_sample_data, _match_columns
from scheduling_system.models.schemas import Teacher, Course, Classroom, SchoolClass, TeachingPlan, Timeslot


def setup_module(module):
    """测试前重置数据库"""
    reset_db()


def teardown_module(module):
    """测试后重置数据库，避免影响其他测试"""
    reset_db()


def _make_csv(headers, rows):
    """生成 CSV 文件内容"""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return output.getvalue().encode("utf-8-sig")


def test_column_matching_teachers():
    """测试教师列名智能匹配"""
    headers = ["教师姓名", "工号", "院系", "职称", "日课时上限", "周课时上限"]
    col_map = _match_columns(headers, "teachers")
    assert "name" in col_map
    assert "employee_id" in col_map
    assert "department" in col_map
    assert col_map["name"] == "教师姓名"
    assert col_map["employee_id"] == "工号"


def test_column_matching_english_headers():
    """测试英文列名匹配"""
    headers = ["name", "employee_id", "department", "title", "max_hours_per_day", "max_hours_per_week"]
    col_map = _match_columns(headers, "teachers")
    assert col_map["name"] == "name"
    assert col_map["employee_id"] == "employee_id"


def test_import_teachers_csv():
    """测试 CSV 导入教师"""
    reset_db()
    csv_content = _make_csv(
        ["姓名", "工号", "院系", "职称", "每日最大课时", "每周最大课时"],
        [["测试教师1", "IMP001", "计算机系", "教授", "6", "20"],
         ["测试教师2", "IMP002", "数学系", "讲师", "8", "24"],
         ["测试教师3", "", "物理系", "副教授", "7", "22"]],
    )

    session = get_session()
    try:
        result = smart_import(csv_content, "teachers.csv", "teachers", session)
        assert result["success"]
        assert result["imported"] == 3
        assert len(result["errors"]) == 0

        teachers = session.query(Teacher).all()
        assert len(teachers) == 3
        assert teachers[2].employee_id is None  # 第三个教师无工号
    finally:
        session.close()


def test_import_teachers_without_employee_id():
    """测试导入无工号教师"""
    reset_db()
    csv_content = _make_csv(
        ["姓名", "院系"],
        [["无工号教师", "外语系"]],
    )

    session = get_session()
    try:
        result = smart_import(csv_content, "teachers.csv", "teachers", session)
        assert result["success"]
        assert result["imported"] == 1

        teacher = session.query(Teacher).filter(Teacher.name == "无工号教师").first()
        assert teacher is not None
        assert teacher.employee_id is None
        assert teacher.department == "外语系"
    finally:
        session.close()


def test_import_courses_csv():
    """测试 CSV 导入课程"""
    reset_db()
    csv_content = _make_csv(
        ["课程名称", "课程代码", "学分学时", "课程类型", "颜色"],
        [["测试课程1", "TC101", "3", "必修", "#FF0000"],
         ["测试课程2", "TC102", "2", "选修", "#00FF00"]],
    )

    session = get_session()
    try:
        result = smart_import(csv_content, "courses.csv", "courses", session)
        assert result["success"]
        assert result["imported"] == 2

        courses = session.query(Course).all()
        assert len(courses) == 2
        assert courses[0].name == "测试课程1"
        assert courses[0].code == "TC101"
    finally:
        session.close()


def test_import_classrooms_csv():
    """测试 CSV 导入教室"""
    reset_db()
    csv_content = _make_csv(
        ["教室名称", "楼栋", "容量", "类型"],
        [["A101", "教学楼A", "60", "多媒体"],
         ["B201", "教学楼B", "120", "普通"]],
    )

    session = get_session()
    try:
        result = smart_import(csv_content, "classrooms.csv", "classrooms", session)
        assert result["success"]
        assert result["imported"] == 2

        rooms = session.query(Classroom).all()
        assert len(rooms) == 2
        assert rooms[0].name == "A101"
        assert rooms[0].capacity == 60
    finally:
        session.close()


def test_import_classes_csv():
    """测试 CSV 导入班级"""
    reset_db()
    csv_content = _make_csv(
        ["班级名称", "年级", "学生人数"],
        [["计算机2301", "2023级", "45"],
         ["计算机2302", "2023级", "42"]],
    )

    session = get_session()
    try:
        result = smart_import(csv_content, "classes.csv", "classes", session)
        assert result["success"]
        assert result["imported"] == 2

        classes = session.query(SchoolClass).all()
        assert len(classes) == 2
        assert classes[0].student_count == 45
    finally:
        session.close()


def test_import_teaching_plans_by_name():
    """测试教学计划按名称导入"""
    reset_db()
    session = get_session()
    try:
        # 先创建基础数据
        session.add(Teacher(name="张老师", employee_id="T001"))
        session.add(Course(name="数学", code="MATH101"))
        session.add(SchoolClass(name="一班", student_count=40))
        session.commit()

        # 导入教学计划
        csv_content = _make_csv(
            ["课程名称", "教师姓名", "班级名称", "每周课时"],
            [["数学", "张老师", "一班", "4"]],
        )
        result = smart_import(csv_content, "plans.csv", "teaching_plans", session)
        assert result["success"]
        assert result["imported"] == 1

        plans = session.query(TeachingPlan).all()
        assert len(plans) == 1
        assert plans[0].weekly_hours == 4
    finally:
        session.close()


def test_import_teaching_plans_missing_teacher():
    """测试教学计划引用不存在的教师"""
    reset_db()
    session = get_session()
    try:
        session.add(Course(name="数学", code="MATH101"))
        session.add(SchoolClass(name="一班", student_count=40))
        session.commit()

        csv_content = _make_csv(
            ["课程名称", "教师姓名", "班级名称", "每周课时"],
            [["数学", "不存在的老师", "一班", "4"]],
        )
        result = smart_import(csv_content, "plans.csv", "teaching_plans", session)
        assert result["imported"] == 0
        assert len(result["errors"]) > 0
        assert "不存在的老师" in result["errors"][0]
    finally:
        session.close()


def test_import_duplicate_update():
    """测试重复导入时更新而非报错"""
    reset_db()
    csv_content = _make_csv(
        ["姓名", "工号", "院系"],
        [["张老师", "DUP001", "计算机系"]],
    )

    session = get_session()
    try:
        # 第一次导入
        result1 = smart_import(csv_content, "teachers.csv", "teachers", session)
        assert result1["imported"] == 1

        # 第二次导入相同数据（应更新而非新增）
        result2 = smart_import(csv_content, "teachers.csv", "teachers", session)
        assert result2["imported"] == 1

        teachers = session.query(Teacher).filter(Teacher.employee_id == "DUP001").all()
        assert len(teachers) == 1  # 仍然只有一条记录
    finally:
        session.close()


def test_generate_template_csv():
    """测试生成 CSV 模板"""
    content, filename = generate_template("teachers", "csv")
    assert filename == "教师导入模板.csv"
    assert b"\xe5\xa7\x93\xe5\x90\x8d" in content  # "姓名" 的 UTF-8 编码


def test_generate_template_xlsx():
    """测试生成 Excel 模板"""
    content, filename = generate_template("teachers", "xlsx")
    assert filename == "教师导入模板.xlsx"
    assert len(content) > 0
    # 验证是有效的 xlsx 文件（PK 头）
    assert content[:2] == b"PK"


def test_generate_template_all_entities():
    """测试所有实体类型的模板生成"""
    for entity in ["teachers", "courses", "classrooms", "classes", "teaching_plans"]:
        content, filename = generate_template(entity, "xlsx")
        assert len(content) > 0
        assert filename.endswith(".xlsx")


def test_load_sample_data():
    """测试一键加载示例数据"""
    reset_db()
    session = get_session()
    try:
        results = load_sample_data(session)
        assert results["teachers"] > 0
        assert results["courses"] > 0
        assert results["classrooms"] > 0
        assert results["classes"] > 0
        assert results["teaching_plans"] > 0
        assert results["timeslots"] == 40

        # 验证数据已入库
        assert session.query(Teacher).count() >= 5
        assert session.query(Course).count() >= 6
        assert session.query(TeachingPlan).count() >= 10
        assert session.query(Timeslot).count() == 40
    finally:
        session.close()


def test_load_sample_data_idempotent():
    """测试示例数据重复加载不重复"""
    reset_db()
    session = get_session()
    try:
        results1 = load_sample_data(session)
        results2 = load_sample_data(session)

        # 第二次加载不应新增数据
        assert results2["teachers"] == 0
        assert results2["courses"] == 0
        assert results2["teaching_plans"] == 0
    finally:
        session.close()
