"""智能导入模块 — 支持 Excel/CSV，列名自动匹配，全实体类型导入"""

import csv
import io
from typing import List, Dict, Tuple, Optional

from sqlalchemy.orm import Session

from scheduling_system.models.schemas import Teacher, Course, Classroom, SchoolClass, TeachingPlan


# ──────────────────────────────────────────────
#  列名别名映射表（中文 → 英文字段名）
# ──────────────────────────────────────────────

_COLUMN_ALIASES: Dict[str, Dict[str, List[str]]] = {
    "teachers": {
        "name":              ["姓名", "教师姓名", "名字", "name", "教师名"],
        "employee_id":       ["工号", "教师工号", "编号", "employee_id", "emp_id", "工号 "],
        "department":        ["院系", "所属院系", "系别", "部门", "department", "单位"],
        "title":             ["职称", "职务", "title", "头衔"],
        "subjects":          ["可授科目", "任课科目", "教授科目", "科目", "subjects", "学科", "教学科目"],
        "unavailable_days":  ["不排课星期", "不可排课日", "休息日", "unavailable_days", "不排课日"],
    },
    "courses": {
        "name":         ["课程名称", "课程名", "name", "科目名称", "科目"],
        "code":         ["课程代码", "课程编号", "code", "课程码"],
        "credit_hours": ["学分学时", "学分", "学时", "credit_hours", "课时"],
        "course_type":  ["课程类型", "类型", "course_type", "类别", "课程类别"],
        "color":        ["颜色", "显示颜色", "color", "标记色"],
    },
    "classrooms": {
        "name":      ["教室名称", "教室名", "name", "房间名", "场地"],
        "building":  ["楼栋", "教学楼", "楼宇", "building", "楼"],
        "capacity":  ["容量", "容纳人数", "座位数", "capacity", "人数"],
        "room_type": ["类型", "教室类型", "room_type", "类别"],
    },
    "classes": {
        "name":          ["班级名称", "班级名", "name", "班名"],
        "grade":         ["年级", "grade", "届"],
        "student_count": ["学生人数", "人数", "student_count", "学生数"],
    },
    "teaching_plans": {
        "course_name":  ["课程名称", "课程", "course_name", "科目"],
        "course_code":  ["课程代码", "课程编号", "course_code"],
        "teacher_name": ["教师姓名", "教师", "teacher_name", "老师"],
        "teacher_emp":  ["教师工号", "工号", "teacher_employee_id"],
        "class_name":   ["班级名称", "班级", "class_name"],
        "weekly_hours": ["每周课时", "周课时", "weekly_hours", "课时"],
        "semester":     ["学期", "semester"],
        "required_room_type": ["教室类型要求", "所需教室类型", "required_room_type"],
        "consecutive":  ["连排", "是否连排", "consecutive"],
    },
}


def _normalize_header(h: str) -> str:
    """标准化表头：去空格、转小写"""
    return str(h).strip().lower()


def _match_columns(headers: List[str], entity: str) -> Dict[str, str]:
    """智能匹配列名，返回 {字段名: 实际表头}"""
    aliases = _COLUMN_ALIASES.get(entity, {})
    result = {}
    normalized_headers = {h: _normalize_header(h) for h in headers}

    for field, alias_list in aliases.items():
        for alias in alias_list:
            norm_alias = _normalize_header(alias)
            for orig_h, norm_h in normalized_headers.items():
                if norm_h == norm_alias and field not in result:
                    result[field] = orig_h
                    break

    return result


def _parse_file(content: bytes, filename: str) -> Tuple[List[str], List[Dict]]:
    """解析文件，返回 (表头列表, 行数据列表)"""
    if filename.endswith((".xlsx", ".xls")):
        return _parse_excel(content)
    elif filename.endswith(".csv"):
        return _parse_csv(content)
    else:
        # 尝试 CSV 解析
        return _parse_csv(content)


def _parse_csv(content: bytes) -> Tuple[List[str], List[Dict]]:
    """解析 CSV 文件"""
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []
    rows = list(reader)
    return list(headers), rows


def _parse_excel(content: bytes) -> Tuple[List[str], List[Dict]]:
    """解析 Excel 文件"""
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return [], []

    headers = [str(h) if h is not None else "" for h in rows[0]]
    data = []
    for row in rows[1:]:
        if all(c is None or str(c).strip() == "" for c in row):
            continue
        row_dict = {}
        for i, h in enumerate(headers):
            val = row[i] if i < len(row) else None
            row_dict[h] = str(val).strip() if val is not None else ""
        data.append(row_dict)

    wb.close()
    return headers, data


def _safe_int(val, default=0):
    """安全转整数"""
    try:
        return int(float(str(val).strip()))
    except (ValueError, TypeError):
        return default


def _safe_str(val):
    """安全转字符串，空返回 None"""
    s = str(val).strip() if val is not None else ""
    return s if s else None


_DAY_MAP = {
    "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7,
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "日": 7, "天": 7,
    "周一": 1, "周二": 2, "周三": 3, "周四": 4, "周五": 5, "周六": 6, "周日": 7, "周天": 7,
    "星期一": 1, "星期二": 2, "星期三": 3, "星期四": 4, "星期五": 5, "星期六": 6, "星期日": 7, "星期天": 7,
    "monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4, "friday": 5, "saturday": 6, "sunday": 7,
    "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6, "sun": 7,
}


def _parse_days(text: str) -> list:
    """解析不排课星期，支持多种格式：'1,3' / '周一,周三' / '星期一,星期三'"""
    text = text.strip()
    if not text:
        return []
    parts = text.replace("，", ",").replace(";", ",").replace("；", ",").split(",")
    days = []
    for part in parts:
        part = part.strip().lower()
        if part in _DAY_MAP:
            d = _DAY_MAP[part]
            if d not in days:
                days.append(d)
    return sorted(days)


# ──────────────────────────────────────────────
#  各实体导入逻辑
# ──────────────────────────────────────────────

def import_teachers(rows: List[Dict], col_map: Dict[str, str], db: Session) -> Tuple[int, List[str]]:
    """导入教师数据"""
    import json as _json
    count = 0
    errors = []
    for i, row in enumerate(rows, start=2):
        try:
            name = row.get(col_map.get("name", ""), "").strip()
            if not name:
                continue
            employee_id = row.get(col_map.get("employee_id", ""), "").strip() or None

            # 检查重复
            existing = None
            if employee_id:
                existing = db.query(Teacher).filter(Teacher.employee_id == employee_id).first()
            if not existing:
                existing = db.query(Teacher).filter(Teacher.name == name,
                                                     Teacher.department == _safe_str(row.get(col_map.get("department", "")))).first()

            dept = _safe_str(row.get(col_map.get("department", "")))
            title = _safe_str(row.get(col_map.get("title", "")))

            # 可授科目：逗号分隔转JSON数组
            subjects_str = row.get(col_map.get("subjects", ""), "").strip()
            subjects_json = None
            if subjects_str:
                subjects_list = [s.strip() for s in subjects_str.replace("，", ",").split(",") if s.strip()]
                if subjects_list:
                    subjects_json = _json.dumps(subjects_list, ensure_ascii=False)

            # 不排课星期：支持 "1,3" 或 "周一,周三" 或 "星期一,星期三"
            unavailable_days_str = row.get(col_map.get("unavailable_days", ""), "").strip()
            unavailable_days_json = None
            if unavailable_days_str:
                days = _parse_days(unavailable_days_str)
                if days:
                    unavailable_days_json = _json.dumps(days)

            if existing:
                existing.name = name
                if employee_id:
                    existing.employee_id = employee_id
                existing.department = dept
                existing.title = title
                if subjects_json is not None:
                    existing.subjects = subjects_json
                if unavailable_days_json is not None:
                    existing.unavailable_days = unavailable_days_json
            else:
                teacher = Teacher(
                    name=name, employee_id=employee_id, department=dept, title=title,
                    subjects=subjects_json, unavailable_days=unavailable_days_json,
                )
                db.add(teacher)
            count += 1
        except Exception as e:
            errors.append(f"第{i}行: {str(e)}")
    return count, errors


def import_courses(rows: List[Dict], col_map: Dict[str, str], db: Session) -> Tuple[int, List[str]]:
    """导入课程数据"""
    count = 0
    errors = []
    for i, row in enumerate(rows, start=2):
        try:
            name = row.get(col_map.get("name", ""), "").strip()
            code = row.get(col_map.get("code", ""), "").strip()
            if not name:
                continue
            if not code:
                code = f"C{count + 1:04d}"

            existing = db.query(Course).filter(Course.code == code).first()
            course_type = row.get(col_map.get("course_type", ""), "必修").strip() or "必修"
            color = row.get(col_map.get("color", ""), "#4A90D9").strip() or "#4A90D9"
            credit = _safe_int(row.get(col_map.get("credit_hours", ""), 2), 2)

            if existing:
                existing.name = name
                existing.credit_hours = credit
                existing.course_type = course_type
                existing.color = color
            else:
                course = Course(name=name, code=code, credit_hours=credit, course_type=course_type, color=color)
                db.add(course)
            count += 1
        except Exception as e:
            errors.append(f"第{i}行: {str(e)}")
    return count, errors


def import_classrooms(rows: List[Dict], col_map: Dict[str, str], db: Session) -> Tuple[int, List[str]]:
    """导入教室数据"""
    count = 0
    errors = []
    for i, row in enumerate(rows, start=2):
        try:
            name = row.get(col_map.get("name", ""), "").strip()
            if not name:
                continue
            existing = db.query(Classroom).filter(Classroom.name == name).first()
            building = _safe_str(row.get(col_map.get("building", "")))
            capacity = _safe_int(row.get(col_map.get("capacity", ""), 60), 60)
            room_type = row.get(col_map.get("room_type", ""), "普通").strip() or "普通"

            if existing:
                existing.building = building
                existing.capacity = capacity
                existing.room_type = room_type
            else:
                room = Classroom(name=name, building=building, capacity=capacity, room_type=room_type)
                db.add(room)
            count += 1
        except Exception as e:
            errors.append(f"第{i}行: {str(e)}")
    return count, errors


def import_classes(rows: List[Dict], col_map: Dict[str, str], db: Session) -> Tuple[int, List[str]]:
    """导入班级数据"""
    count = 0
    errors = []
    for i, row in enumerate(rows, start=2):
        try:
            name = row.get(col_map.get("name", ""), "").strip()
            if not name:
                continue
            existing = db.query(SchoolClass).filter(SchoolClass.name == name).first()
            grade = _safe_str(row.get(col_map.get("grade", "")))
            student_count = _safe_int(row.get(col_map.get("student_count", ""), 40), 40)

            if existing:
                existing.grade = grade
                existing.student_count = student_count
            else:
                cls = SchoolClass(name=name, grade=grade, student_count=student_count)
                db.add(cls)
            count += 1
        except Exception as e:
            errors.append(f"第{i}行: {str(e)}")
    return count, errors


def import_teaching_plans(rows: List[Dict], col_map: Dict[str, str], db: Session) -> Tuple[int, List[str]]:
    """导入教学计划 — 支持按名称/工号/代码引用教师、课程、班级"""
    count = 0
    errors = []
    for i, row in enumerate(rows, start=2):
        try:
            # 查找课程
            course = None
            course_code = row.get(col_map.get("course_code", ""), "").strip()
            course_name = row.get(col_map.get("course_name", ""), "").strip()
            if course_code:
                course = db.query(Course).filter(Course.code == course_code).first()
            if not course and course_name:
                course = db.query(Course).filter(Course.name == course_name).first()
            if not course:
                errors.append(f"第{i}行: 未找到课程 '{course_name or course_code}'")
                continue

            # 查找教师
            teacher = None
            teacher_emp = row.get(col_map.get("teacher_emp", ""), "").strip()
            teacher_name = row.get(col_map.get("teacher_name", ""), "").strip()
            if teacher_emp:
                teacher = db.query(Teacher).filter(Teacher.employee_id == teacher_emp).first()
            if not teacher and teacher_name:
                teacher = db.query(Teacher).filter(Teacher.name == teacher_name).first()
            if not teacher:
                errors.append(f"第{i}行: 未找到教师 '{teacher_name or teacher_emp}'")
                continue

            # 查找班级
            class_name = row.get(col_map.get("class_name", ""), "").strip()
            cls = db.query(SchoolClass).filter(SchoolClass.name == class_name).first()
            if not cls:
                errors.append(f"第{i}行: 未找到班级 '{class_name}'")
                continue

            weekly_hours = _safe_int(row.get(col_map.get("weekly_hours", ""), 2), 2)
            semester = row.get(col_map.get("semester", ""), "2025-2026-1").strip() or "2025-2026-1"
            room_type = _safe_str(row.get(col_map.get("required_room_type", "")))
            consecutive_str = row.get(col_map.get("consecutive", ""), "否").strip()
            consecutive = consecutive_str in ("是", "True", "true", "1", "yes", "Y")

            # 检查是否已存在相同计划
            existing = db.query(TeachingPlan).filter(
                TeachingPlan.course_id == course.id,
                TeachingPlan.teacher_id == teacher.id,
                TeachingPlan.class_id == cls.id,
                TeachingPlan.semester == semester,
            ).first()

            if existing:
                existing.weekly_hours = weekly_hours
                existing.required_room_type = room_type
                existing.consecutive = consecutive
            else:
                plan = TeachingPlan(
                    course_id=course.id, teacher_id=teacher.id, class_id=cls.id,
                    weekly_hours=weekly_hours, semester=semester,
                    required_room_type=room_type, consecutive=consecutive,
                )
                db.add(plan)
            count += 1
        except Exception as e:
            errors.append(f"第{i}行: {str(e)}")
    return count, errors


# ──────────────────────────────────────────────
#  统一入口
# ──────────────────────────────────────────────

_IMPORTERS = {
    "teachers": import_teachers,
    "courses": import_courses,
    "classrooms": import_classrooms,
    "classes": import_classes,
    "teaching_plans": import_teaching_plans,
}


def smart_import(content: bytes, filename: str, entity: str, db: Session) -> dict:
    """智能导入入口

    Args:
        content: 文件二进制内容
        filename: 文件名（用于判断格式）
        entity: 实体类型 teachers/courses/classrooms/classes/teaching_plans
        db: 数据库会话

    Returns:
        {"success": bool, "imported": int, "errors": list, "matched_columns": dict}
    """
    if entity not in _IMPORTERS:
        return {"success": False, "imported": 0, "errors": [f"不支持的实体类型: {entity}"], "matched_columns": {}}

    # 解析文件
    try:
        headers, rows = _parse_file(content, filename)
    except Exception as e:
        return {"success": False, "imported": 0, "errors": [f"文件解析失败: {str(e)}"], "matched_columns": {}}

    if not headers:
        return {"success": False, "imported": 0, "errors": ["文件为空或格式错误"], "matched_columns": {}}

    # 智能匹配列名
    col_map = _match_columns(headers, entity)

    # 执行导入
    importer = _IMPORTERS[entity]
    count, errors = importer(rows, col_map, db)
    db.commit()

    return {
        "success": True,
        "imported": count,
        "errors": errors,
        "matched_columns": col_map,
        "total_rows": len(rows),
    }


# ──────────────────────────────────────────────
#  模板生成
# ──────────────────────────────────────────────

TEMPLATES: Dict[str, Dict] = {
    "teachers": {
        "filename": "教师导入模板.xlsx",
        "headers": ["姓名", "工号", "院系", "职称", "可授科目", "不排课星期"],
        "samples": [
            ["张教授", "T001", "计算机系", "教授", "计算机,Python,数据库", ""],
            ["李讲师", "T002", "数学系", "讲师", "数学,线性代数", "周三"],
            ["王副教授", "", "物理系", "副教授", "物理", "周一,周五"],
        ],
    },
    "courses": {
        "filename": "课程导入模板.xlsx",
        "headers": ["课程名称", "课程代码", "学分学时", "课程类型", "颜色"],
        "samples": [
            ["高等数学", "MATH101", "4", "必修", "#4A90D9"],
            ["Python编程", "CS101", "3", "必修", "#50C878"],
            ["数据结构实验", "CS201L", "2", "实验", "#FF6B6B"],
        ],
    },
    "classrooms": {
        "filename": "教室导入模板.xlsx",
        "headers": ["教室名称", "楼栋", "容量", "类型"],
        "samples": [
            ["A101", "教学楼A", "60", "多媒体"],
            ["B201", "教学楼B", "120", "普通"],
            ["C301机房", "实验楼", "40", "机房"],
        ],
    },
    "classes": {
        "filename": "班级导入模板.xlsx",
        "headers": ["班级名称", "年级", "学生人数"],
        "samples": [
            ["计算机2301", "2023级", "45"],
            ["计算机2302", "2023级", "42"],
            ["软件2301", "2023级", "40"],
        ],
    },
    "teaching_plans": {
        "filename": "教学计划导入模板.xlsx",
        "headers": ["课程名称", "课程代码", "教师姓名", "教师工号", "班级名称", "每周课时", "学期", "教室类型要求", "是否连排"],
        "samples": [
            ["高等数学", "MATH101", "张教授", "T001", "计算机2301", "4", "2025-2026-1", "", "否"],
            ["Python编程", "CS101", "李讲师", "T002", "计算机2301", "3", "2025-2026-1", "机房", "否"],
            ["数据结构实验", "CS201L", "张教授", "T001", "计算机2302", "2", "2025-2026-1", "实验室", "是"],
        ],
    },
}


def generate_template(entity: str, fmt: str = "xlsx") -> Tuple[bytes, str]:
    """生成模板文件

    Args:
        entity: 实体类型
        fmt: 格式 xlsx 或 csv

    Returns:
        (文件内容, 文件名)
    """
    if entity not in TEMPLATES:
        raise ValueError(f"不支持的实体类型: {entity}")

    tpl = TEMPLATES[entity]
    filename = tpl["filename"] if fmt == "xlsx" else tpl["filename"].replace(".xlsx", ".csv")

    if fmt == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(tpl["headers"])
        for row in tpl["samples"]:
            writer.writerow(row)
        return output.getvalue().encode("utf-8-sig"), filename

    # Excel 格式
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    wb = Workbook()
    ws = wb.active
    ws.title = entity

    # 表头样式
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="4A90D9", end_color="4A90D9", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )

    # 写表头
    for col_idx, header in enumerate(tpl["headers"], 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    # 写示例数据
    for row_idx, row_data in enumerate(tpl["samples"], 2):
        for col_idx, val in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="center", vertical="center")

    # 自动列宽
    for col_idx in range(1, len(tpl["headers"]) + 1):
        max_len = len(str(tpl["headers"][col_idx - 1]))
        for row_data in tpl["samples"]:
            if col_idx <= len(row_data):
                max_len = max(max_len, len(str(row_data[col_idx - 1])))
        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = max_len + 4

    # 冻结首行
    ws.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue(), filename


# ──────────────────────────────────────────────
#  示例数据加载
# ──────────────────────────────────────────────

def load_sample_data(db: Session) -> dict:
    """一键加载示例数据，方便用户快速体验"""
    import json as _json
    results = {"teachers": 0, "courses": 0, "classrooms": 0, "classes": 0, "teaching_plans": 0, "timeslots": 0}

    # 教师（含可授科目和不排课星期）
    teachers_data = [
        {"name": "张教授", "employee_id": "T001", "department": "计算机系", "title": "教授", "subjects": _json.dumps(["计算机", "Python", "数据库"], ensure_ascii=False), "unavailable_days": _json.dumps([6, 7])},
        {"name": "李讲师", "employee_id": "T002", "department": "计算机系", "title": "讲师", "subjects": _json.dumps(["计算机", "数据结构"], ensure_ascii=False), "unavailable_days": _json.dumps([3])},
        {"name": "王副教授", "employee_id": "T003", "department": "数学系", "title": "副教授", "subjects": _json.dumps(["数学"], ensure_ascii=False), "unavailable_days": _json.dumps([1, 5])},
        {"name": "赵教授", "employee_id": "T004", "department": "数学系", "title": "教授", "subjects": _json.dumps(["数学", "线性代数"], ensure_ascii=False)},
        {"name": "陈讲师", "employee_id": "T005", "department": "外语系", "title": "讲师", "subjects": _json.dumps(["外语", "英语"], ensure_ascii=False)},
    ]
    for t in teachers_data:
        if not db.query(Teacher).filter(Teacher.employee_id == t["employee_id"]).first():
            db.add(Teacher(**t))
            results["teachers"] += 1

    # 课程（课程即学科，课程名称即为学科名称）
    courses_data = [
        {"name": "高等数学", "code": "MATH101", "credit_hours": 4, "course_type": "必修", "color": "#4A90D9"},
        {"name": "Python编程", "code": "CS101", "credit_hours": 3, "course_type": "必修", "color": "#50C878"},
        {"name": "数据结构", "code": "CS201", "credit_hours": 4, "course_type": "必修", "color": "#FF6B6B"},
        {"name": "大学英语", "code": "ENG101", "credit_hours": 3, "course_type": "必修", "color": "#FFD93D"},
        {"name": "线性代数", "code": "MATH102", "credit_hours": 3, "course_type": "必修", "color": "#6C5CE7"},
        {"name": "数据库原理", "code": "CS301", "credit_hours": 3, "course_type": "必修", "color": "#A29BFE"},
    ]
    for c in courses_data:
        if not db.query(Course).filter(Course.code == c["code"]).first():
            db.add(Course(**c))
            results["courses"] += 1
    db.flush()

    # 教室
    rooms_data = [
        {"name": "A101", "building": "教学楼A", "capacity": 60, "room_type": "多媒体"},
        {"name": "A102", "building": "教学楼A", "capacity": 60, "room_type": "多媒体"},
        {"name": "B201", "building": "教学楼B", "capacity": 120, "room_type": "普通"},
        {"name": "C301机房", "building": "实验楼", "capacity": 50, "room_type": "机房"},
        {"name": "C302实验室", "building": "实验楼", "capacity": 40, "room_type": "实验室"},
    ]
    for r in rooms_data:
        if not db.query(Classroom).filter(Classroom.name == r["name"]).first():
            db.add(Classroom(**r))
            results["classrooms"] += 1
    db.flush()

    # 班级
    classes_data = [
        {"name": "计算机2301", "grade": "2023级", "student_count": 45},
        {"name": "计算机2302", "grade": "2023级", "student_count": 42},
        {"name": "软件2301", "grade": "2023级", "student_count": 40},
    ]
    for c in classes_data:
        if not db.query(SchoolClass).filter(SchoolClass.name == c["name"]).first():
            db.add(SchoolClass(**c))
            results["classes"] += 1
    db.flush()

    # 教学计划
    t1 = db.query(Teacher).filter(Teacher.employee_id == "T001").first()
    t2 = db.query(Teacher).filter(Teacher.employee_id == "T002").first()
    t3 = db.query(Teacher).filter(Teacher.employee_id == "T003").first()
    t4 = db.query(Teacher).filter(Teacher.employee_id == "T004").first()
    t5 = db.query(Teacher).filter(Teacher.employee_id == "T005").first()
    c_math = db.query(Course).filter(Course.code == "MATH101").first()
    c_py = db.query(Course).filter(Course.code == "CS101").first()
    c_ds = db.query(Course).filter(Course.code == "CS201").first()
    c_eng = db.query(Course).filter(Course.code == "ENG101").first()
    c_la = db.query(Course).filter(Course.code == "MATH102").first()
    c_db = db.query(Course).filter(Course.code == "CS301").first()
    cls1 = db.query(SchoolClass).filter(SchoolClass.name == "计算机2301").first()
    cls2 = db.query(SchoolClass).filter(SchoolClass.name == "计算机2302").first()
    cls3 = db.query(SchoolClass).filter(SchoolClass.name == "软件2301").first()

    plans_data = []
    if t1 and c_py and cls1:
        plans_data.append({"course_id": c_py.id, "teacher_id": t1.id, "class_id": cls1.id, "weekly_hours": 3})
    if t2 and c_ds and cls1:
        plans_data.append({"course_id": c_ds.id, "teacher_id": t2.id, "class_id": cls1.id, "weekly_hours": 4})
    if t3 and c_math and cls1:
        plans_data.append({"course_id": c_math.id, "teacher_id": t3.id, "class_id": cls1.id, "weekly_hours": 4})
    if t4 and c_la and cls1:
        plans_data.append({"course_id": c_la.id, "teacher_id": t4.id, "class_id": cls1.id, "weekly_hours": 3})
    if t5 and c_eng and cls1:
        plans_data.append({"course_id": c_eng.id, "teacher_id": t5.id, "class_id": cls1.id, "weekly_hours": 2})
    if t1 and c_db and cls2:
        plans_data.append({"course_id": c_db.id, "teacher_id": t1.id, "class_id": cls2.id, "weekly_hours": 3})
    if t2 and c_py and cls2:
        plans_data.append({"course_id": c_py.id, "teacher_id": t2.id, "class_id": cls2.id, "weekly_hours": 3})
    if t3 and c_math and cls2:
        plans_data.append({"course_id": c_math.id, "teacher_id": t3.id, "class_id": cls2.id, "weekly_hours": 4})
    if t2 and c_ds and cls3:
        plans_data.append({"course_id": c_ds.id, "teacher_id": t2.id, "class_id": cls3.id, "weekly_hours": 4})
    if t5 and c_eng and cls3:
        plans_data.append({"course_id": c_eng.id, "teacher_id": t5.id, "class_id": cls3.id, "weekly_hours": 2})

    for p in plans_data:
        existing = db.query(TeachingPlan).filter(
            TeachingPlan.course_id == p["course_id"],
            TeachingPlan.teacher_id == p["teacher_id"],
            TeachingPlan.class_id == p["class_id"],
        ).first()
        if not existing:
            db.add(TeachingPlan(**p, semester="2025-2026-1"))
            results["teaching_plans"] += 1

    # 默认时间段
    from scheduling_system.models.schemas import Timeslot
    if db.query(Timeslot).count() == 0:
        time_config = [
            (1, "08:00", "08:45", True), (2, "08:55", "09:40", True),
            (3, "10:00", "10:45", True), (4, "10:55", "11:40", True),
            (5, "14:00", "14:45", False), (6, "14:55", "15:40", False),
            (7, "16:00", "16:45", False), (8, "16:55", "17:40", False),
        ]
        for day in range(1, 6):
            for period, start, end, is_morning in time_config:
                db.add(Timeslot(day_of_week=day, period=period, start_time=start, end_time=end, is_morning=is_morning))
        results["timeslots"] = 40

    db.commit()
    return results


# ──────────────────────────────────────────────
#  旧课表导入（Excel 网格格式）
# ──────────────────────────────────────────────

import re as _re

# 解析单元格文本的正则：课程名(教师名)[教室名]
_CELL_RE = _re.compile(r"^\s*([^(\[\s]+)\s*(?:\(([^)]+)\))?\s*(?:\[([^\]]+)\])?\s*$")


def _parse_timetable_cell(text: str) -> dict:
    """解析课表单元格文本

    支持格式：
      "数学(张老师)[A101]" -> {course: "数学", teacher: "张老师", classroom: "A101"}
      "数学(张老师)"       -> {course: "数学", teacher: "张老师", classroom: None}
      "数学[A101]"         -> {course: "数学", teacher: None, classroom: "A101"}
      "数学"               -> {course: "数学", teacher: None, classroom: None}
    """
    text = str(text).strip() if text else ""
    if not text:
        return {"course": None, "teacher": None, "classroom": None}
    m = _CELL_RE.match(text)
    if not m:
        return {"course": text, "teacher": None, "classroom": None}
    return {
        "course": m.group(1).strip() if m.group(1) else None,
        "teacher": m.group(2).strip() if m.group(2) else None,
        "classroom": m.group(3).strip() if m.group(3) else None,
    }


def _parse_period_label(text: str) -> int:
    """解析节次标签，返回节次数字（1~12），无法解析返回0"""
    text = str(text).strip() if text else ""
    if not text:
        return 0
    # 提取数字部分
    nums = _re.findall(r"\d+", text)
    if nums:
        p = int(nums[0])
        if 1 <= p <= 12:
            return p
    return 0


def import_timetable_from_excel(
    content: bytes,
    db: Session,
    class_name: str = "导入班级",
    semester: str = "2025-2026-1",
) -> dict:
    """从Excel文件导入旧课表

    Excel格式：网格结构，第一行为星期标签（周一~周五），第一列为节次标签（第1节...）。
    每个单元格包含文本如 "数学(张老师)[A101]" 或仅 "数学"。

    Args:
        content: Excel文件二进制内容
        db: 数据库会话
        class_name: 班级名称（默认"导入班级"）
        semester: 学期（默认"2025-2026-1"）

    Returns:
        {"success": bool, "imported": int, "errors": list, "details": dict}
    """
    from openpyxl import load_workbook
    from scheduling_system.models.schemas import Timeslot, Schedule

    errors = []
    imported = 0
    details = {"teachers": 0, "courses": 0, "classrooms": 0, "plans": 0, "schedules": 0}

    # 1. 读取Excel
    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        wb.close()
    except Exception as e:
        return {"success": False, "imported": 0, "errors": [f"Excel文件解析失败: {str(e)}"], "details": details}

    if not rows or len(rows) < 2:
        return {"success": False, "imported": 0, "errors": ["Excel文件为空或格式不正确"], "details": details}

    # 2. 检测网格结构
    header_row = rows[0]
    # 解析第一行，找出星期列
    day_columns = {}  # col_index -> day_of_week
    for col_idx, cell in enumerate(header_row):
        if cell is None:
            continue
        text = str(cell).strip()
        day = _DAY_MAP.get(text.lower()) or _DAY_MAP.get(text)
        if day:
            day_columns[col_idx] = day

    if not day_columns:
        return {"success": False, "imported": 0, "errors": ["无法识别星期列，请在第一行使用 周一~周日 或 星期一~星期日"], "details": details}

    # 3. 查找或创建班级
    cls = db.query(SchoolClass).filter(SchoolClass.name == class_name).first()
    if not cls:
        cls = SchoolClass(name=class_name, grade="导入", student_count=40)
        db.add(cls)
        db.flush()

    # 4. 确保时间段存在（如果数据库中没有时间段，创建默认的）
    existing_timeslots = db.query(Timeslot).all()
    ts_map = {}  # (day_of_week, period) -> timeslot_id
    for ts in existing_timeslots:
        ts_map[(ts.day_of_week, ts.period)] = ts.id

    # 5. 遍历数据行
    for row in rows[1:]:
        if not row or all(c is None or str(c).strip() == "" for c in row):
            continue

        # 解析第一列的节次标签
        period = _parse_period_label(row[0])
        if period == 0:
            continue

        for col_idx, day_of_week in day_columns.items():
            if col_idx >= len(row):
                continue
            cell_text = row[col_idx]
            if cell_text is None or str(cell_text).strip() == "":
                continue

            parsed = _parse_timetable_cell(cell_text)
            course_name = parsed["course"]
            teacher_name = parsed["teacher"]
            classroom_name = parsed["classroom"]

            if not course_name:
                continue

            # 查找或创建课程
            course = db.query(Course).filter(Course.name == course_name).first()
            if not course:
                course = Course(name=course_name, code=f"IMP{course_name[:4]}{imported+1:04d}",
                                credit_hours=2, course_type="必修", color="#4A90D9")
                db.add(course)
                db.flush()
                details["courses"] += 1

            # 查找或创建教师
            teacher = None
            if teacher_name:
                teacher = db.query(Teacher).filter(Teacher.name == teacher_name).first()
                if not teacher:
                    teacher = Teacher(name=teacher_name, subjects=None)
                    db.add(teacher)
                    db.flush()
                    details["teachers"] += 1

            # 查找或创建教室
            classroom = None
            if classroom_name:
                classroom = db.query(Classroom).filter(Classroom.name == classroom_name).first()
                if not classroom:
                    classroom = Classroom(name=classroom_name, capacity=60, room_type="普通")
                    db.add(classroom)
                    db.flush()
                    details["classrooms"] += 1

            # 创建或查找教学计划
            plan = None
            if teacher:
                plan = db.query(TeachingPlan).filter(
                    TeachingPlan.course_id == course.id,
                    TeachingPlan.teacher_id == teacher.id,
                    TeachingPlan.class_id == cls.id,
                    TeachingPlan.semester == semester,
                ).first()

            if not plan:
                if teacher:
                    plan = TeachingPlan(
                        course_id=course.id, teacher_id=teacher.id, class_id=cls.id,
                        weekly_hours=1, semester=semester,
                    )
                    db.add(plan)
                    db.flush()
                    details["plans"] += 1
                else:
                    # 没有教师信息，创建一个占位教师
                    placeholder = db.query(Teacher).filter(Teacher.name == "待分配教师").first()
                    if not placeholder:
                        placeholder = Teacher(name="待分配教师", subjects=None)
                        db.add(placeholder)
                        db.flush()
                        details["teachers"] += 1
                    plan = TeachingPlan(
                        course_id=course.id, teacher_id=placeholder.id, class_id=cls.id,
                        weekly_hours=1, semester=semester,
                    )
                    db.add(plan)
                    db.flush()
                    details["plans"] += 1

            # 查找或创建时间段
            ts_key = (day_of_week, period)
            ts_id = ts_map.get(ts_key)
            if not ts_id:
                # 创建时间段
                is_morning = period <= 4
                start_time = "08:00"
                end_time = "08:45"
                # 根据节次估算时间
                time_slots_default = [
                    ("08:00", "08:45"), ("08:55", "09:40"), ("10:00", "10:45"), ("10:55", "11:40"),
                    ("14:00", "14:45"), ("14:55", "15:40"), ("16:00", "16:45"), ("16:55", "17:40"),
                    ("19:00", "19:45"), ("19:55", "20:40"), ("20:50", "21:35"), ("21:45", "22:30"),
                ]
                if 1 <= period <= len(time_slots_default):
                    start_time, end_time = time_slots_default[period - 1]

                new_ts = Timeslot(
                    day_of_week=day_of_week, period=period,
                    start_time=start_time, end_time=end_time, is_morning=is_morning,
                )
                db.add(new_ts)
                db.flush()
                ts_id = new_ts.id
                ts_map[ts_key] = ts_id

            # 创建排课记录（检查是否已存在）
            existing_sched = db.query(Schedule).filter(
                Schedule.teaching_plan_id == plan.id,
                Schedule.timeslot_id == ts_id,
            ).first()

            if not existing_sched:
                sched = Schedule(
                    teaching_plan_id=plan.id,
                    classroom_id=classroom.id if classroom else None,
                    timeslot_id=ts_id,
                    week_type=0,
                    is_manual=True,
                )
                db.add(sched)
                db.flush()
                details["schedules"] += 1

            imported += 1

    db.commit()
    return {
        "success": True,
        "imported": imported,
        "errors": errors,
        "details": details,
    }
