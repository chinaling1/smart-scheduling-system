"""API 层包 — 路由聚合"""

from scheduling_system.api.teachers import router as teachers_router
from scheduling_system.api.courses import router as courses_router
from scheduling_system.api.classrooms import router as classrooms_router
from scheduling_system.api.classes import router as classes_router
from scheduling_system.api.teaching_plans import router as plans_router
from scheduling_system.api.timeslots import router as timeslots_router
from scheduling_system.api.scheduling import router as scheduling_router
from scheduling_system.api.export import router as export_router

__all__ = [
    "teachers_router",
    "courses_router",
    "classrooms_router",
    "classes_router",
    "plans_router",
    "timeslots_router",
    "scheduling_router",
    "export_router",
]
