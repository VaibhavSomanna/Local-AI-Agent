from openai import OpenAI
from dotenv import load_dotenv
import os

load_dotenv()

openai_key = os.getenv("AZURE_OPENAI_API_KEY")
base_url = os.getenv("AZURE_OPENAI_BASE_URL")

if not openai_key:
    print("Key not found")
else:
    print("Key found")

client = OpenAI(
    api_key=openai_key,
    base_url=base_url
)
response = client.chat.completions.create(
    model="gpt-5-mini",  # or your Azure deployment name
    messages=[
        {"role": "system", 
        "content": """
        You are a helpful assistant.
        Explain with only 2 sentences"""},
        
        {"role": "user", "content": "Explain SSL in simple terms"}],
    
)
print(response)


#stream=stream.completions.create(
#    {"role":"system","content":"You are a helpful assistant"},
#    {"role":"user","content":"Explain SSL in simple terms"}
#)