"""班级管理 CRUD API"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from scheduling_system.models.database import get_db
from scheduling_system.models.schemas import SchoolClass
from scheduling_system.api.schemas import ClassCreate, ClassUpdate, ClassResponse

router = APIRouter(prefix="/api/classes", tags=["班级管理"])


@router.get("", response_model=List[ClassResponse])
def list_classes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """获取班级列表"""
    return db.query(SchoolClass).offset(skip).limit(limit).all()


@router.get("/{class_id}", response_model=ClassResponse)
def get_class(class_id: int, db: Session = Depends(get_db)):
    """获取班级详情"""
    cls = db.query(SchoolClass).filter(SchoolClass.id == class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="班级不存在")
    return cls


@router.post("", response_model=ClassResponse)
def create_class(cls: ClassCreate, db: Session = Depends(get_db)):
    """创建班级"""
    existing = db.query(SchoolClass).filter(SchoolClass.name == cls.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="班级名称已存在")
    db_class = SchoolClass(**cls.model_dump())
    db.add(db_class)
    db.commit()
    db.refresh(db_class)
    return db_class


@router.put("/{class_id}", response_model=ClassResponse)
def update_class(class_id: int, cls: ClassUpdate, db: Session = Depends(get_db)):
    """更新班级"""
    db_class = db.query(SchoolClass).filter(SchoolClass.id == class_id).first()
    if not db_class:
        raise HTTPException(status_code=404, detail="班级不存在")
    for key, value in cls.model_dump(exclude_unset=True).items():
        setattr(db_class, key, value)
    db.commit()
    db.refresh(db_class)
    return db_class


@router.delete("/{class_id}")
def delete_class(class_id: int, db: Session = Depends(get_db)):
    """删除班级"""
    db_class = db.query(SchoolClass).filter(SchoolClass.id == class_id).first()
    if not db_class:
        raise HTTPException(status_code=404, detail="班级不存在")
    db.delete(db_class)
    db.commit()
    return {"success": True, "message": "班级已删除"}
