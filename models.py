from sqlalchemy import Column, Integer, String, Float, Date
from database import Base

class Entry(Base):
    __tablename__ = "entries"

    id = Column(Integer, primary_key=True, index=True)
    amount = Column(Float, nullable=False)
    type = Column(String, index=True, nullable=False) # e.g., 'income', 'expense'
    category = Column(String, index=True, nullable=False)
    date = Column(Date, index=True, nullable=False)
    notes = Column(String, nullable=True)
