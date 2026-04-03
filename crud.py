from sqlalchemy.orm import Session
from sqlalchemy import func
import models
import schemas
from typing import Optional
from datetime import date
from user_database import User

def get_user_by_username(db: Session, username: str):
    return db.query(User).filter(User.username == username).first()

def create_user(db: Session, user: schemas.UserCreate):
    db_user = User(username=user.username, role=user.role, hashed_password=user.password, login_count=0)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def increment_login_count(db: Session, user: User):
    user.login_count += 1
    db.commit()

def get_entry(db: Session, entry_id: int):
    return db.query(models.Entry).filter(models.Entry.id == entry_id).first()

def get_entries(
    db: Session, 
    skip: int = 0, 
    limit: int = 100, 
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    category: Optional[str] = None,
    type: Optional[str] = None
):
    query = db.query(models.Entry)
    
    if start_date:
        query = query.filter(models.Entry.date >= start_date)
    if end_date:
        query = query.filter(models.Entry.date <= end_date)
    if category:
        query = query.filter(models.Entry.category == category)
    if type:
        query = query.filter(models.Entry.type == type)
        
    return query.offset(skip).limit(limit).all()

def create_entry(db: Session, entry: schemas.EntryCreate):
    db_entry = models.Entry(**entry.model_dump())
    db.add(db_entry)
    db.commit()
    db.refresh(db_entry)
    return db_entry

def update_entry(db: Session, db_entry: models.Entry, entry: dict):
    for key, value in entry.items():
        setattr(db_entry, key, value)
    db.commit()
    db.refresh(db_entry)
    return db_entry

def delete_entry(db: Session, entry_id: int):
    db_entry = db.query(models.Entry).filter(models.Entry.id == entry_id).first()
    if db_entry:
        db.delete(db_entry)
        db.commit()
    return db_entry

def get_analytics_summary(db: Session, limit_recent: int = 5):
    # 1. Totals
    total_income = db.query(func.sum(models.Entry.amount)).filter(models.Entry.type == 'income').scalar() or 0.0
    total_expenses = db.query(func.sum(models.Entry.amount)).filter(models.Entry.type == 'expense').scalar() or 0.0
    current_balance = total_income - total_expenses
    
    # 2. Category Breakdown
    category_data = db.query(
        models.Entry.type,
        models.Entry.category,
        func.sum(models.Entry.amount)
    ).group_by(models.Entry.type, models.Entry.category).all()
    
    category_breakdown = {"income": {}, "expense": {}}
    for t, c, amount in category_data:
        if t in category_breakdown:
            category_breakdown[t][c] = amount
            
    # 3. Monthly Totals
    # SQLAlchemy SQLite specific extraction using substring of date string 
    monthly_data = db.query(
        func.substr(models.Entry.date, 1, 7).label("month"),
        models.Entry.type,
        func.sum(models.Entry.amount)
    ).group_by("month", models.Entry.type).all()
    
    monthly_totals = {}
    for month, t, amount in monthly_data:
        if month not in monthly_totals:
            monthly_totals[month] = {"income": 0.0, "expenses": 0.0}
        
        key = "expenses" if t == "expense" else t
        monthly_totals[month][key] = amount
        
    # 4. Recent Activity
    recent_activity = db.query(models.Entry).order_by(models.Entry.date.desc()).limit(limit_recent).all()
    
    return schemas.AnalyticsSummary(
        total_income=total_income,
        total_expenses=total_expenses,
        current_balance=current_balance,
        category_breakdown=category_breakdown,
        monthly_totals=monthly_totals,
        recent_activity=recent_activity
    )

