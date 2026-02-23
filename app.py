import streamlit as st
import requests

# The URL of your running FastAPI server
API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="AI Rehab Assistant", layout="centered")

st.title("🏃‍♂️ AI Rehab Assistant")
st.write("Dynamic physical therapy planning powered by generative AI.")

# Create two tabs for the two different user roles
tab1, tab2 = st.tabs(["🩺 Doctor Intake", "🏋️ Athlete Dashboard"])

# --- TAB 1: DOCTOR INTAKE ---
with tab1:
    st.header("New Patient Intake")
    
    athlete_name = st.text_input("Athlete Name", placeholder="e.g., John Doe")
    report_text = st.text_area("Medical Report Findings", height=150, placeholder="Paste MRI or X-ray text findings here...")
    
    if st.button("Generate Initial Plan"):
        if athlete_name and report_text:
            with st.spinner("AI is analyzing the report..."):
                # Send the data to your FastAPI backend
                payload = {"athlete_name": athlete_name, "report_text": report_text}
                try:
                    response = requests.post(f"{API_URL}/analyze_report", json=payload)
                    
                    if response.status_code == 200:
                        data = response.json()
                        st.success(f"Profile created! User ID: {data['user_id']}")
                        
                        st.subheader("Day 1 Plan:")
                        for ex in data["day_1_plan"]:
                            st.info(f"**{ex['name']}** - {ex['sets']} sets x {ex['reps']} reps\n\n*Notes: {ex['notes']}*")
                    else:
                        st.error(f"Error: {response.text}")
                except requests.exceptions.ConnectionError:
                    st.error("Failed to connect to the backend. Is your FastAPI server running?")
        else:
            st.warning("Please provide both a name and a medical report.")

# --- TAB 2: ATHLETE DASHBOARD ---
with tab2:
    st.header("Daily Progress Log")
    
    # In a real app, the user would be logged in. Here we just ask for their ID.
    user_id = st.number_input("Enter your User ID", min_value=1, step=1)
    
    st.write("How was your workout today?")
    pain_level = st.slider("Pain Level (1 = No Pain, 10 = Severe Pain)", 1, 10, 5)
    completed = st.checkbox("I completed all exercises")
    
    if st.button("Submit Log & Get Tomorrow's Plan"):
        with st.spinner("Adjusting your program..."):
            payload = {
                "user_id": user_id,
                "pain_level": pain_level,
                "completed": completed
            }
            try:
                response = requests.post(f"{API_URL}/log_progress", json=payload)
                
                if response.status_code == 200:
                    data = response.json()
                    st.success(data["message"])
                    
                    st.subheader("Adjusted Plan:")
                    for ex in data["new_plan"]:
                        st.info(f"**{ex['name']}** - {ex['sets']} sets x {ex['reps']} reps\n\n*Notes: {ex['notes']}*")
                elif response.status_code == 404:
                    st.error("User ID not found or no active plan.")
                else:
                    st.error(f"Error: {response.text}")
            except requests.exceptions.ConnectionError:
                    st.error("Failed to connect to the backend. Is your FastAPI server running?")