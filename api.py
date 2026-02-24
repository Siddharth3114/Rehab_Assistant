from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from enum import Enum
from google import genai
from google.genai import types
import json
import os
from dotenv import load_dotenv

load_dotenv()

# --- NEW IMPORTS FOR DATABASE ---
from sqlalchemy.orm import Session
from fastapi import Depends
import sql_models
from database import SessionLocal, engine

# ---DATA MODELS---

class Severity(str, Enum):
    MILD = "Grade 1"
    MODERATE = "Grade 2"
    SEVERE = "Grade 3"

class BodyPart(str, Enum):
    KNEE = "Knee"
    SHOULDER = "Shoulder"
    ANKLE = "Ankle"
    BACK = "Back"

class Injury(BaseModel):
    part: BodyPart
    diagnosis: str
    severity: Severity
    surgical_intervention: bool

class Exercise(BaseModel):
    name: str
    sets: int
    reps: int
    notes: str
    difficulty_level: int

class DailyLog(BaseModel):
    pain_level: int
    completed: bool

# --- NEW: REQUEST BODIES FOR THE API ---

class AnalysisRequest(BaseModel):
    athlete_name: str
    report_text: str

class AdjustmentRequest(BaseModel):
    current_plan: List[Exercise]
    log: DailyLog

# --- INITIALIZE APP ---
app = FastAPI(title="AI Rehab Agent")

# Ensure tables are created
sql_models.Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- RE-USE YOUR LOGIC CLASSES ---

class RehabEngine:
    def get_template(self, injury: Injury) -> List[Exercise]:
        # Simple logic for the prototype
        if injury.part == BodyPart.KNEE:
            if injury.severity in [Severity.SEVERE, Severity.MODERATE]:
                return [
                    Exercise(name="Heel Slides", sets=3, reps=10, notes="Keep heel on bed", difficulty_level=2),
                    Exercise(name="Quad Sets", sets=3, reps=10, notes="Push knee down", difficulty_level=2)
                ]
            else:
                return [
                    Exercise(name="Mini Squats", sets=3, reps=8, notes="30 degrees only", difficulty_level=5)
                ]
        return [Exercise(name="Rest", sets=0, reps=0, notes="Consult Physio", difficulty_level=1)]

    def adjust(self, plan: List[Exercise], log: DailyLog) -> List[Exercise]:
        new_plan = []
        for ex in plan:
            # We must explicitly create a copy to avoid mutating the input
            new_ex = ex.model_copy() 
            
            if log.pain_level > 5:
                new_ex.sets = max(1, new_ex.sets - 1)
                new_ex.notes += " (Reduced volume)"
            elif log.pain_level <= 2:
                new_ex.reps += 2
                new_ex.notes += " (Increased volume)"
            
            new_plan.append(new_ex)
        return new_plan

# --- DEFINE THE API ROUTES ---

@app.post("/analyze_report")
async def analyze_report(request: AnalysisRequest, db: Session = Depends(get_db)):
    """
    Step 1: Parse report (Gemini) -> Save User (SQLite) -> Save Day 1 Plan (SQLite)
    """
    # 1. SECURELY LOAD KEY & INITIALIZE GEMINI
    API_KEY = os.getenv("GEMINI_API_KEY")
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API Key not configured in .env file.")
    
    client = genai.Client(api_key=API_KEY)
    
    schema = {
        "type": "OBJECT",
        "properties": {
            "part": {"type": "STRING", "enum": ["Knee", "Shoulder", "Ankle", "Back"]},
            "diagnosis": {"type": "STRING"},
            "severity": {"type": "STRING", "enum": ["Grade 1", "Grade 2", "Grade 3"]},
            "surgical_intervention": {"type": "BOOLEAN"}
        },
        "required": ["part", "diagnosis", "severity", "surgical_intervention"]
    }

    # 2. CALL GEMINI FOR REAL EXTRACTION
    try:
        prompt = f"""
        Extract injury data from: {request.report_text}
        Rules: Map 'mild' to 'Grade 1', 'moderate' to 'Grade 2', 'severe/tear' to 'Grade 3'. 
        If surgery or 'post-op' is mentioned, set surgical_intervention to true.
        """
        response = client.models.generate_content(
            model="gemini-flash-latest",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=schema
            )
        )
        # Parse the JSON string from Gemini into a Python dictionary, then to our Pydantic model
        data = json.loads(response.text)
        injury = Injury(**data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Extraction Error: {str(e)}")
    
    # 3. GENERATE PLAN FROM AI DATA
    engine = RehabEngine()
    plan_exercises = engine.get_template(injury)

    # 4. SAVE USER TO DATABASE
    db_user = sql_models.User(
        name=request.athlete_name,
        injury_part=injury.part.value,
        injury_diagnosis=injury.diagnosis,
        injury_severity=injury.severity.value,
        is_surgical=injury.surgical_intervention
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user) # Get the new User ID

    # 5. SAVE PLAN TO DATABASE
    exercises_json_string = json.dumps([ex.model_dump() for ex in plan_exercises])
    
    db_plan = sql_models.Plan(
        day_number=1,
        exercises_json=exercises_json_string,
        owner_id=db_user.id
    )
    db.add(db_plan)
    db.commit()

    return {
        "message": f"Successfully created profile for {db_user.name}",
        "user_id": db_user.id,
        "day_1_plan": plan_exercises
    }

@app.post("/adjust_plan", response_model=List[Exercise])
async def adjust_plan(request: AdjustmentRequest):
    """
    Step 2: Send current plan + pain log -> Get Day 2 Plan
    """
    engine = RehabEngine()
    new_plan = engine.adjust(request.current_plan, request.log)
    return new_plan

# Create the tables automatically
sql_models.Base.metadata.create_all(bind=engine)

# Dependency: This function gives a fresh DB session to each request
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class DailyFeedback(BaseModel):
    user_id: int
    pain_level: int
    completed: bool

@app.post("/log_progress")
async def log_progress(feedback: DailyFeedback, db: Session = Depends(get_db)):
    """
    Step 2: Get user's last plan -> Adjust based on pain -> Save new plan
    """
    # 1. READ: Find the user's most recent plan
    last_plan_record = db.query(sql_models.Plan).filter(
        sql_models.Plan.owner_id == feedback.user_id
    ).order_by(sql_models.Plan.day_number.desc()).first()

    if not last_plan_record:
        raise HTTPException(status_code=404, detail="No active plan found for this user.")

    # 2. DESERIALIZE: Convert the JSON string back into our Pydantic classes
    raw_exercises = json.loads(last_plan_record.exercises_json)
    current_exercises = [Exercise(**ex) for ex in raw_exercises]

    # 3. UPDATE: Run the Engine
    engine = RehabEngine()
    log = DailyLog(pain_level=feedback.pain_level, completed=feedback.completed)
    new_exercises = engine.adjust(current_exercises, log)

    # 4. CREATE: Save tomorrow's plan
    new_plan_record = sql_models.Plan(
        day_number=last_plan_record.day_number + 1,
        exercises_json=json.dumps([ex.model_dump() for ex in new_exercises]),
        owner_id=feedback.user_id
    )
    db.add(new_plan_record)
    db.commit()

    return {
        "message": f"Generated Day {new_plan_record.day_number} Plan",
        "new_plan": new_exercises
    }
