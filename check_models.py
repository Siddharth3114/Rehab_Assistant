import google.genai as genai
import os

# PASTE YOUR API KEY HERE
API_KEY = "AIzaSyBZltduNAkTJpNjdOFVCvKSrOI-6dkx9WM"
genai.configure(api_key=API_KEY)

print("Searching for available models...")
for m in genai.list_models():
    if 'generateContent' in m.supported_generation_methods:
        print(f"- Found: {m.name}")