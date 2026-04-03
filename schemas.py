from pydantic import BaseModel, ConfigDict
from typing import Optional, Literal
from datetime import date

class UserBase(BaseModel):
    username: str
    role: Literal["Viewer", "Analyst", "Admin"]

class UserCreate(UserBase):
    password: str

class User(UserBase):
    id: int
    login_count: int
    model_config = ConfigDict(from_attributes=True)

class TokenRequest(BaseModel):
    username: str
    password: str

class EntryBase(BaseModel):
    amount: float
    type: Literal["income", "expense"]
    category: str
    date: date
    notes: Optional[str] = None

class EntryCreate(EntryBase):
    pass

class EntryUpdate(EntryBase):
    amount: Optional[float] = None
    type: Optional[Literal["income", "expense"]] = None
    category: Optional[str] = None
    date: Optional[date] = None

class Entry(EntryBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

class AnalyticsSummary(BaseModel):
    total_income: float
    total_expenses: float
    current_balance: float
    category_breakdown: dict[str, dict[str, float]]
    monthly_totals: dict[str, dict[str, float]]
    recent_activity: list[Entry]
