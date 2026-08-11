import requests
import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GROQ_API_KEY", "").replace("GROQ_API_KEY=", "").strip()

if not api_key:
    raise RuntimeError("GROQ_API_KEY is not set")

url = "https://api.groq.com/openai/v1/models"
headers = {
    "Authorization": f"Bearer {api_key}"
}
response = requests.get(url, headers=headers, timeout=15)
print(response.json())
