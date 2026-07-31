"""教室管理 CRUD API"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from scheduling_system.models.database import get_db
from scheduling_system.models.schemas import Classroom
from scheduling_system.api.schemas import ClassroomCreate, ClassroomUpdate, ClassroomResponse

router = APIRouter(prefix="/api/classrooms", tags=["教室管理"])


@router.get("", response_model=List[ClassroomResponse])
def list_classrooms(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """获取教室列表"""
    return db.query(Classroom).offset(skip).limit(limit).all()


@router.get("/{classroom_id}", response_model=ClassroomResponse)
def get_classroom(classroom_id: int, db: Session = Depends(get_db)):
    """获取教室详情"""
    room = db.query(Classroom).filter(Classroom.id == classroom_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="教室不存在")
    return room


@router.post("", response_model=ClassroomResponse)
def create_classroom(room: ClassroomCreate, db: Session = Depends(get_db)):
    """创建教室"""
    existing = db.query(Classroom).filter(Classroom.name == room.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="教室名称已存在")
    db_room = Classroom(**room.model_dump())
    db.add(db_room)
    db.commit()
    db.refresh(db_room)
    return db_room


@router.put("/{classroom_id}", response_model=ClassroomResponse)
def update_classroom(classroom_id: int, room: ClassroomUpdate, db: Session = Depends(get_db)):
    """更新教室"""
    db_room = db.query(Classroom).filter(Classroom.id == classroom_id).first()
    if not db_room:
        raise HTTPException(status_code=404, detail="教室不存在")
    for key, value in room.model_dump(exclude_unset=True).items():
        setattr(db_room, key, value)
    db.commit()
    db.refresh(db_room)
    return db_room


@router.delete("/{classroom_id}")
def delete_classroom(classroom_id: int, db: Session = Depends(get_db)):
    """删除教室"""
    db_room = db.query(Classroom).filter(Classroom.id == classroom_id).first()
    if not db_room:
        raise HTTPException(status_code=404, detail="教室不存在")
    db.delete(db_room)
    db.commit()
    return {"success": True, "message": "教室已删除"}
