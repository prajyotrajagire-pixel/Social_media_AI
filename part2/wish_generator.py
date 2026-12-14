import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()


def generate_birthday_wish(name, relationship, tone, platform):

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("GROQ_API_KEY is missing from .env file.")

    client = Groq(api_key=api_key)

    prompt = f"""
    Create a beautiful personalized birthday wish.

    Person's name: {name}
    Relationship: {relationship}
    Tone: {tone}
    Social media platform: {platform}

    Requirements:
    1. Address the person by their name.
    2. Make the message suitable for the selected platform.
    3. Use appropriate birthday emojis.
    4. Make the message natural and meaningful.
    5. Avoid generic messages.
    6. Do not include explanations.
    7. Return only the birthday wish.
    """

    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {
                "role": "system",
                "content": "You are a creative AI birthday wish generator."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.8,
        max_completion_tokens=400
    )

    wish = response.choices[0].message.content

    if not wish:
        raise ValueError("AI returned an empty birthday wish.")

    return wish.strip()