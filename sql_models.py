from sqlalchemy import Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True) # e.g., "Athlete John"
    
    # Injury Details (Stored as simple strings for now)
    injury_part = Column(String)      # "Knee"
    injury_diagnosis = Column(String) # "ACL Tear"
    injury_severity = Column(String)  # "Grade 3"
    is_surgical = Column(Boolean, default=False)

    # Relationship: One User has many Plans (history)
    plans = relationship("Plan", back_populates="owner")

class Plan(Base):
    __tablename__ = "plans"

    id = Column(Integer, primary_key=True, index=True)
    day_number = Column(Integer) # Day 1, Day 2, etc.
    
    # We store the entire workout as a JSON string for simplicity in SQLite
    # e.g., '[{"name": "Squat", "sets": 3...}]'
    exercises_json = Column(String) 
    
    completed = Column(Boolean, default=False)
    owner_id = Column(Integer, ForeignKey("users.id"))

    owner = relationship("User", back_populates="plans")