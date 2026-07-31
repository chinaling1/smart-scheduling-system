"""Pydantic 模型 — API 请求/响应数据校验"""

from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime


# ──────────────────────────────────────────────
#  教师
# ──────────────────────────────────────────────

class TeacherBase(BaseModel):
    name: str = Field(..., max_length=50, description="姓名")
    employee_id: Optional[str] = Field(None, max_length=20, description="工号（可选）")
    department: Optional[str] = Field(None, max_length=100, description="所属院系")
    title: Optional[str] = Field(None, max_length=50, description="职称")
    subjects: Optional[str] = Field(None, description="可授科目JSON数组，如[\"数学\",\"计算机\"]，空表示不限")
    max_hours_per_day: int = Field(8, ge=1, le=24, description="每日最大课时")
    max_hours_per_week: int = Field(30, ge=1, le=80, description="每周最大课时")
    preferred_timeslots: Optional[str] = Field(None, description="偏好时间段JSON")
    unavailable_timeslots: Optional[str] = Field(None, description="不可用时间段JSON")
    unavailable_days: Optional[str] = Field(None, description="不可排课星期JSON数组，如[1,3]表示周一周三")


class TeacherCreate(TeacherBase):
    pass


class TeacherUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=50)
    employee_id: Optional[str] = Field(None, max_length=20)
    department: Optional[str] = None
    title: Optional[str] = None
    subjects: Optional[str] = None
    max_hours_per_day: Optional[int] = Field(None, ge=1, le=24)
    max_hours_per_week: Optional[int] = Field(None, ge=1, le=80)
    preferred_timeslots: Optional[str] = None
    unavailable_timeslots: Optional[str] = None
    unavailable_days: Optional[str] = None


class TeacherResponse(TeacherBase):
    id: int
    created_at: Optional[str] = None

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────
#  课程
# ──────────────────────────────────────────────

class CourseBase(BaseModel):
    name: str = Field(..., max_length=100, description="课程名称")
    code: str = Field(..., max_length=30, description="课程代码")
    subject: Optional[str] = Field(None, max_length=50, description="所属学科")
    credit_hours: int = Field(2, ge=1, le=10, description="学分学时")
    course_type: str = Field("必修", description="课程类型")
    color: str = Field("#4A90D9", max_length=7, description="显示颜色")


class CourseCreate(CourseBase):
    pass


class CourseUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    code: Optional[str] = Field(None, max_length=30)
    subject: Optional[str] = Field(None, max_length=50)
    credit_hours: Optional[int] = Field(None, ge=1, le=10)
    course_type: Optional[str] = None
    color: Optional[str] = Field(None, max_length=7)


class CourseResponse(CourseBase):
    id: int
    created_at: Optional[str] = None

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────
#  教室
# ──────────────────────────────────────────────

class ClassroomBase(BaseModel):
    name: str = Field(..., max_length=50, description="教室名称")
    building: Optional[str] = Field(None, max_length=50, description="楼栋")
    capacity: int = Field(60, ge=1, le=1000, description="容纳人数")
    room_type: str = Field("普通", description="教室类型")


class ClassroomCreate(ClassroomBase):
    pass


class ClassroomUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=50)
    building: Optional[str] = None
    capacity: Optional[int] = Field(None, ge=1, le=1000)
    room_type: Optional[str] = None


class ClassroomResponse(ClassroomBase):
    id: int
    created_at: Optional[str] = None

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────
#  班级
# ──────────────────────────────────────────────

class ClassBase(BaseModel):
    name: str = Field(..., max_length=50, description="班级名称")
    grade: Optional[str] = Field(None, max_length=20, description="年级")
    student_count: int = Field(40, ge=1, le=500, description="学生人数")


class ClassCreate(ClassBase):
    pass


class ClassUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=50)
    grade: Optional[str] = None
    student_count: Optional[int] = Field(None, ge=1, le=500)


class ClassResponse(ClassBase):
    id: int
    created_at: Optional[str] = None

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────
#  教学计划
# ──────────────────────────────────────────────

class TeachingPlanBase(BaseModel):
    course_id: int = Field(..., description="课程ID")
    teacher_id: int = Field(..., description="教师ID")
    class_id: int = Field(..., description="班级ID")
    weekly_hours: int = Field(2, ge=1, le=10, description="每周课时数")
    semester: str = Field("2025-2026-1", description="学期")
    required_room_type: Optional[str] = Field(None, description="所需教室类型")
    consecutive: bool = Field(False, description="是否连排")


class TeachingPlanCreate(TeachingPlanBase):
    pass


class TeachingPlanUpdate(BaseModel):
    course_id: Optional[int] = None
    teacher_id: Optional[int] = None
    class_id: Optional[int] = None
    weekly_hours: Optional[int] = Field(None, ge=1, le=10)
    semester: Optional[str] = None
    required_room_type: Optional[str] = None
    consecutive: Optional[bool] = None


class TeachingPlanResponse(TeachingPlanBase):
    id: int

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────
#  时间段
# ──────────────────────────────────────────────

class TimeslotBase(BaseModel):
    day_of_week: int = Field(..., ge=1, le=7, description="星期几 1-7")
    period: int = Field(..., ge=1, le=12, description="第几节课 1-12")
    start_time: Optional[str] = Field(None, description="开始时间 HH:MM")
    end_time: Optional[str] = Field(None, description="结束时间 HH:MM")
    is_morning: bool = Field(False, description="是否上午")
    is_available: bool = Field(True, description="是否可用")


class TimeslotCreate(TimeslotBase):
    pass


class TimeslotResponse(TimeslotBase):
    id: int

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────
#  排课
# ──────────────────────────────────────────────

class ScheduleTriggerRequest(BaseModel):
    population_size: int = Field(50, ge=10, le=500, description="种群大小")
    generations: int = Field(200, ge=10, le=1000, description="迭代代数")
    crossover_rate: float = Field(0.8, ge=0, le=1, description="交叉概率")
    mutation_rate: float = Field(0.1, ge=0, le=1, description="变异概率")
    elite_count: int = Field(2, ge=0, le=10, description="精英保留数")


class ScheduleAdjustRequest(BaseModel):
    schedule_id: int = Field(..., description="排课记录ID")
    new_timeslot_id: Optional[int] = Field(None, description="新时间段ID")
    new_classroom_id: Optional[int] = Field(None, description="新教室ID")


class ScheduleResponse(BaseModel):
    id: int
    teaching_plan_id: int
    classroom_id: Optional[int]
    timeslot_id: int
    day_of_week: int
    period: int
    start_time: str
    end_time: str
    teacher_name: str
    class_name: str
    course_name: str
    course_color: str
    classroom_name: str
    week_type: int
    is_manual: bool


# ──────────────────────────────────────────────
#  通用响应
# ──────────────────────────────────────────────

class ApiResponse(BaseModel):
    success: bool = True
    message: str = ""
    data: Optional[dict] = None


class PaginatedResponse(BaseModel):
    success: bool = True
    total: int = 0
    items: List[dict] = []
