"""时间段管理 API"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from scheduling_system.models.database import get_db, init_db
from scheduling_system.models.schemas import Timeslot
from scheduling_system.api.schemas import TimeslotCreate, TimeslotResponse

router = APIRouter(prefix="/api/timeslots", tags=["时间段管理"])

# 默认时间段模板：5天 x 每天8节
DEFAULT_TIMESLOTS = [
    (1, 1, "08:00", "08:45", True), (1, 2, "08:55", "09:40", True),
    (1, 3, "10:00", "10:45", True), (1, 4, "10:55", "11:40", True),
    (1, 5, "14:00", "14:45", False), (1, 6, "14:55", "15:40", False),
    (1, 7, "16:00", "16:45", False), (1, 8, "16:55", "17:40", False),
    (2, 1, "08:00", "08:45", True), (2, 2, "08:55", "09:40", True),
    (2, 3, "10:00", "10:45", True), (2, 4, "10:55", "11:40", True),
    (2, 5, "14:00", "14:45", False), (2, 6, "14:55", "15:40", False),
    (2, 7, "16:00", "16:45", False), (2, 8, "16:55", "17:40", False),
    (3, 1, "08:00", "08:45", True), (3, 2, "08:55", "09:40", True),
    (3, 3, "10:00", "10:45", True), (3, 4, "10:55", "11:40", True),
    (3, 5, "14:00", "14:45", False), (3, 6, "14:55", "15:40", False),
    (3, 7, "16:00", "16:45", False), (3, 8, "16:55", "17:40", False),
    (4, 1, "08:00", "08:45", True), (4, 2, "08:55", "09:40", True),
    (4, 3, "10:00", "10:45", True), (4, 4, "10:55", "11:40", True),
    (4, 5, "14:00", "14:45", False), (4, 6, "14:55", "15:40", False),
    (4, 7, "16:00", "16:45", False), (4, 8, "16:55", "17:40", False),
    (5, 1, "08:00", "08:45", True), (5, 2, "08:55", "09:40", True),
    (5, 3, "10:00", "10:45", True), (5, 4, "10:55", "11:40", True),
    (5, 5, "14:00", "14:45", False), (5, 6, "14:55", "15:40", False),
    (5, 7, "16:00", "16:45", False), (5, 8, "16:55", "17:40", False),
]


@router.get("", response_model=List[TimeslotResponse])
def list_timeslots(db: Session = Depends(get_db)):
    """获取时间段列表"""
    return db.query(Timeslot).order_by(Timeslot.day_of_week, Timeslot.period).all()


@router.post("", response_model=TimeslotResponse)
def create_timeslot(ts: TimeslotCreate, db: Session = Depends(get_db)):
    """创建时间段"""
    existing = db.query(Timeslot).filter(
        Timeslot.day_of_week == ts.day_of_week,
        Timeslot.period == ts.period,
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="该时间段已存在")
    db_ts = Timeslot(**ts.model_dump())
    db.add(db_ts)
    db.commit()
    db.refresh(db_ts)
    return db_ts


@router.post("/init-default")
def init_default_timeslots(db: Session = Depends(get_db)):
    """初始化默认时间段（周一至周五，每天8节）"""
    count = 0
    for day, period, start, end, is_morning in DEFAULT_TIMESLOTS:
        existing = db.query(Timeslot).filter(
            Timeslot.day_of_week == day,
            Timeslot.period == period,
        ).first()
        if not existing:
            db.add(Timeslot(
                day_of_week=day, period=period,
                start_time=start, end_time=end, is_morning=is_morning,
            ))
            count += 1
    db.commit()
    return {"success": True, "message": f"已初始化{count}个时间段"}


@router.put("/{ts_id}/toggle-available")
def toggle_available(ts_id: int, db: Session = Depends(get_db)):
    """切换时间段可用状态"""
    ts = db.query(Timeslot).filter(Timeslot.id == ts_id).first()
    if not ts:
        raise HTTPException(status_code=404, detail="时间段不存在")
    ts.is_available = not ts.is_available
    db.commit()
    return {"success": True, "is_available": ts.is_available}


@router.delete("/{ts_id}")
def delete_timeslot(ts_id: int, db: Session = Depends(get_db)):
    """删除时间段"""
    ts = db.query(Timeslot).filter(Timeslot.id == ts_id).first()
    if not ts:
        raise HTTPException(status_code=404, detail="时间段不存在")
    db.delete(ts)
    db.commit()
    return {"success": True, "message": "时间段已删除"}
