import os
from dotenv import load_dotenv
from groq import Groq

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

api_key = os.getenv("GROQ_API_KEY", "").strip()

if not api_key:
    print("API KEY NOT FOUND")

else:
    print("API KEY FOUND")
    print("Starts with gsk_:", api_key.startswith("gsk_"))

    try:
        client = Groq(api_key=api_key)

        result = client.models.list()

        print("Groq authentication successful!")

    except Exception as e:
        print("ERROR TYPE:", type(e).__name__)
        print("STATUS:", getattr(e, "status_code", "Unknown"))
        print("ERROR DETAILS:", str(e))