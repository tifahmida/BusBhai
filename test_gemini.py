import os
from google import genai

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="Hello Gemini! Introduce yourself as the AI travel assistant for BusBhai, a smart bus ticket management system in Bangladesh."
)

print(response.text)