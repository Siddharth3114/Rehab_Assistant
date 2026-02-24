import google.genai as genai
import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request

API_KEY = os.getenv("GEMINI_API_KEY") 
if not API_KEY:
    raise HTTPException(status_code=500, detail="API Key not configured.")

genai.Client(api_key=API_KEY)

print("Searching for available models...")
for m in genai.list_models():
    if 'generateContent' in m.supported_generation_methods:
        print(f"- Found: {m.name}")
