from typing import List, Optional
from pydantic import BaseModel
from enum import Enum
from google import genai
from google.genai import types
import json
import time
import os
from dotenv import load_dotenv

# --- 1. DATA MODELS ---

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
    diagnosis: str # e.g., "ACL Tear"
    severity: Severity
    surgical_intervention: bool # Did they have surgery?

class Exercise(BaseModel):
    name: str
    sets: int
    reps: int
    notes: str
    difficulty_level: int # 1 = Easy, 10 = Hard

class DailyLog(BaseModel):
    pain_level: int # 1-10 scale
    completed: bool
    notes: Optional[str] = None

# --- 2. THE REHAB ENGINE ---

class RehabEngine:
    def __init__(self):
        # In a real app, this comes from a Database or RAG system
        self.exercise_library = {
            "knee_mild": [
                Exercise(name="Heel Slides", sets=3, reps=10, notes="Keep heel on bed", difficulty_level=2),
                Exercise(name="Quad Sets", sets=3, reps=10, notes="Push knee down", difficulty_level=2)
            ],
            "knee_moderate": [
                Exercise(name="Mini Squats", sets=3, reps=8, notes="Only go down 30 degrees", difficulty_level=5),
                Exercise(name="Straight Leg Raise", sets=3, reps=10, notes="Keep leg straight", difficulty_level=4)
            ]
        }

    def generate_initial_plan(self, injury: Injury) -> List[Exercise]:
        """
        Maps the injury data to a starting protocol.
        """
        print(f"--> Generating plan for: {injury.severity} {injury.diagnosis} ({injury.part.value})")
        
        # Simple heuristic logic (Decision Tree style)
        if injury.part == BodyPart.KNEE:
            if injury.severity == Severity.SEVERE or injury.severity == Severity.MODERATE:
                # Start conservative
                return self.exercise_library["knee_mild"]
            else:
                return self.exercise_library["knee_moderate"]
        
        # Default fallback
        return [Exercise(name="Rest & Ice", sets=0, reps=0, notes="Consult Physio", difficulty_level=1)]

    def adjust_plan_dynamic(self, current_plan: List[Exercise], log: DailyLog) -> List[Exercise]:
        """
        The Feedback Loop: Adjusts specific parameters based on user pain.
        """
        new_plan = []
        
        print(f"--> Analyzing Daily Log: Pain Level {log.pain_level}/10")

        for ex in current_plan:
            # COPY the exercise so we don't mutate the template
            new_ex = ex.model_copy()

            if log.pain_level > 5:
                # REGRESSION LOGIC: Reduce volume
                print(f"   ! High Pain detected. Reducing intensity for {new_ex.name}.")
                new_ex.sets = max(1, new_ex.sets - 1)
                new_ex.notes += " (Intensity reduced due to pain)"
            
            elif log.pain_level <= 2:
                # PROGRESSION LOGIC: Increase volume
                print(f"   ! Low Pain detected. Increasing intensity for {new_ex.name}.")
                new_ex.reps += 2
                new_ex.notes += " (Reps increased - good job!)"
            
            new_plan.append(new_ex)
            
        return new_plan
    
# --- 3. THE NEW & IMPROVED EXTRACTOR ---

def real_gemini_extractor(report_text: str) -> Injury:
    """
    Uses the new Google GenAI SDK to extract data.
    Includes error handling for 'Too Many Requests'.
    """
    API_KEY = os.getenv("GEMINI_API_KEY") 
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API Key not configured.")
    
    # 1. Initialize the new Client
    client = genai.Client(api_key=API_KEY)

    # 2. Define the JSON Schema (The new SDK loves strict schemas)
    # This tells the AI exactly what format we want.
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

    prompt = f"""
    Analyze the following doctor's findings and extract the injury details.
    REPORT: "{report_text}"
    
    Rules:
    - Map 'mild' -> 'Grade 1', 'moderate' -> 'Grade 2', 'severe/tear' -> 'Grade 3'.
    - If surgery is mentioned, set surgical_intervention to true.
    """

    print(f"\nSending report to Gemini 1.5 Flash...")

    # 3. Retry Loop (Fixes the "429 Quota" crashes)
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-flash-latest", 
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema
                )
            )
            
            # Success! Print and Parse
            print(f"AI Response: {response.text}")
            data = json.loads(response.text)
            
            return Injury(
                part=BodyPart(data["part"]),
                diagnosis=data["diagnosis"],
                severity=Severity(data["severity"]),
                surgical_intervention=data["surgical_intervention"]
            )

        except Exception as e:
            if "429" in str(e):
                wait_time = (attempt + 1) * 5
                print(f"   ! Quota hit. Waiting {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print(f"Critical Error: {e}")
                raise e # Stop if it's not a quota error

    raise Exception("Failed after 3 retries due to quota limits.")

# --- MAIN EXECUTION FLOW ---

if __name__ == "__main__":
    # 1. Real Report Input
    doctor_report = "MRI confirms a complete tear of the ACL in the left knee. Patient has not undergone surgery yet."
    
    # 2. Extract Data using Gemini
    # REPLACE the old mock call with this:
    try:
        patient_injury = real_gemini_extractor(doctor_report)
    except Exception as e:
        print(f"Error parsing AI response: {e}")
        exit()

    # ... (The rest of your code remains exactly the same!)
    engine = RehabEngine()
    todays_workout = engine.generate_initial_plan(patient_injury)
    # ...
    
    print("\n--- DAY 1 PLAN ---")
    for ex in todays_workout:
        print(f"- {ex.name}: {ex.sets} sets x {ex.reps} reps ({ex.notes})")

    # 4. Simulate User Feedback (The "Loop")
    print("\n... User performs workout ...")
    user_log = DailyLog(pain_level=7, completed=True) # Ouch, it hurt!
    
    # 5. Adjust for Tomorrow
    tomorrows_workout = engine.adjust_plan_dynamic(todays_workout, user_log)
    
    print("\n--- DAY 2 PLAN (ADAPTED) ---")
    for ex in tomorrows_workout:
        print(f"- {ex.name}: {ex.sets} sets x {ex.reps} reps ({ex.notes})")