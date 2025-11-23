# a python script to check the available gemini models
# import os
import google.generativeai as genai
from dotenv import load_dotenv
import os

# 1. Load environment variables
load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY")

if not api_key:
    print("❌ Error: GOOGLE_API_KEY not found in .env file.")
    exit()

# 2. Configure the library
genai.configure(api_key=api_key)

print(f"🔑 Using API Key: {api_key[:5]}...{api_key[-4:]}")
print("\n📡 Connecting to Google GenAI to list models...\n")

try:
    # 3. List all models
    count = 0
    for m in genai.list_models():
        # We are specifically interested in models that support 'generateContent'
        if 'generateContent' in m.supported_generation_methods:
            print(f"✅ Model Name: {m.name}")
            print(f"   Display Name: {m.display_name}")
            print("-" * 40)
            count += 1
    
    if count == 0:
        print("⚠️ No models found that support 'generateContent'. Check your API key permissions.")
    else:
        print(f"\nFound {count} models available for text generation.")

except Exception as e:
    print(f"\n❌ Error fetching models: {e}")
    print("\n💡 Troubleshooting Tips:")
    print("1. Ensure your API key is from Google AI Studio (https://aistudio.google.com/).")
    print("2. If you are using Vertex AI (Google Cloud), you need a different library setup.") 