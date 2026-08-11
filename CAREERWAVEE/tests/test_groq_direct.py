"""
Test Groq API directly
"""
import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

print("Testing Groq API directly...")
print(f"API Key found: {bool(api_key)}")

if api_key:
    try:
        client = Groq(api_key=api_key)
        print("Groq client created")
        
        message = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            max_tokens=100,
            messages=[
                {"role": "user", "content": "What is machine learning in one sentence?"}
            ]
        )
        
        print("Response received:")
        print(message.choices[0].message.content)
    except Exception as e:
        print(f"Error: {type(e).__name__}: {e}")
else:
    print("API Key not found!")
