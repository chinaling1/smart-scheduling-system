"""时间段管理 API"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session

from scheduling_system.models.database import get_db, init_db
from scheduling_system.models.schemas import Timeslot
from scheduling_system.api.schemas import TimeslotCreate, TimeslotUpdate, TimeslotResponse

router = APIRouter(prefix="/api/timeslots", tags=["时间段管理"])

# 默认时间段模板：每天8节的时间配置
# (period, start_time, end_time, is_morning)
DEFAULT_PERIOD_CONFIG = [
    (1, "08:00", "08:45", True), (2, "08:55", "09:40", True),
    (3, "10:00", "10:45", True), (4, "10:55", "11:40", True),
    (5, "14:00", "14:45", False), (6, "14:55", "15:40", False),
    (7, "16:00", "16:45", False), (8, "16:55", "17:40", False),
]

_DAY_NAMES = {1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五", 6: "周六", 7: "周日"}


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
def init_default_timeslots(
    days: int = Query(5, ge=1, le=7, description="排课天数 1-7，默认5天"),
    db: Session = Depends(get_db),
):
    """初始化默认时间段（周一至周五或自定义天数，每天8节）"""
    count = 0
    for day in range(1, days + 1):
        for period, start, end, is_morning in DEFAULT_PERIOD_CONFIG:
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
    day_desc = "、".join(_DAY_NAMES.get(d, f"星期{d}") for d in range(1, days + 1))
    return {"success": True, "message": f"已初始化{count}个时间段（{day_desc}，每天8节）"}


@router.post("/init-custom")
def init_custom_timeslots(
    days: List[int] = Body(..., description="排课星期列表，如 [1,2,3,4,5] 或 [1,2,3,4,5,6]"),
    periods_per_day: int = Body(..., ge=1, le=12, description="每天节次数"),
    start_times: List[str] = Body(default=[], description="每节开始时间列表，如 ['08:00','08:55']"),
    morning_count: int = Body(default=4, ge=0, le=12, description="上午节次数"),
    db: Session = Depends(get_db),
):
    """自定义初始化时间段

    支持自定义排课天数（1~7天）、每天节次数、每节开始时间、上午节次数。
    会清空现有时间段后重新创建。
    """
    # 参数校验
    for d in days:
        if d < 1 or d > 7:
            raise HTTPException(status_code=400, detail=f"无效的星期值: {d}，应为1-7")

    if start_times and len(start_times) < periods_per_day:
        raise HTTPException(status_code=400, detail=f"开始时间数量({len(start_times)})少于每天节次数({periods_per_day})")

    # 默认时间模板（如果未提供start_times）
    default_times = [
        ("08:00", "08:45"), ("08:55", "09:40"), ("10:00", "10:45"), ("10:55", "11:40"),
        ("14:00", "14:45"), ("14:55", "15:40"), ("16:00", "16:45"), ("16:55", "17:40"),
        ("19:00", "19:45"), ("19:55", "20:40"), ("20:50", "21:35"), ("21:45", "22:30"),
    ]

    # 清空现有时间段
    db.query(Timeslot).delete()
    db.flush()

    count = 0
    for day in sorted(set(days)):
        for period in range(1, periods_per_day + 1):
            if start_times:
                start_time = start_times[period - 1]
                # 估算结束时间（45分钟后）
                try:
                    sh, sm = map(int, start_time.split(":"))
                    em = sm + 45
                    eh = sh + em // 60
                    em = em % 60
                    end_time = f"{eh:02d}:{em:02d}"
                except (ValueError, IndexError):
                    end_time = ""
            else:
                idx = period - 1
                if idx < len(default_times):
                    start_time, end_time = default_times[idx]
                else:
                    start_time = end_time = ""

            is_morning = period <= morning_count

            db.add(Timeslot(
                day_of_week=day, period=period,
                start_time=start_time, end_time=end_time, is_morning=is_morning,
            ))
            count += 1

    db.commit()
    day_desc = "、".join(_DAY_NAMES.get(d, f"星期{d}") for d in sorted(set(days)))
    return {
        "success": True,
        "message": f"已初始化{count}个时间段（{day_desc}，每天{periods_per_day}节）",
        "count": count,
    }


@router.put("/{ts_id}", response_model=TimeslotResponse)
def update_timeslot(ts_id: int, ts_update: TimeslotUpdate, db: Session = Depends(get_db)):
    """更新时间段信息（时间范围、可用状态等）"""
    ts = db.query(Timeslot).filter(Timeslot.id == ts_id).first()
    if not ts:
        raise HTTPException(status_code=404, detail="时间段不存在")
    update_data = ts_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(ts, key, value)
    db.commit()
    db.refresh(ts)
    return ts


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
