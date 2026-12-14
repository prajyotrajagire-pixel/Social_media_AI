import os
from dotenv import load_dotenv
from groq import Groq

# Load environment variables from .env
load_dotenv()

# Get Groq API key
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError(
        "GROQ_API_KEY is missing. Please check your .env file."
    )

# Initialize Groq client with a timeout
client = Groq(
    api_key=api_key,
    timeout=15.0,
    max_retries=1
)


# --------------------------------------------------
# PLATFORM-SPECIFIC INSTRUCTIONS
# --------------------------------------------------

PLATFORM_INSTRUCTIONS = {
    "Instagram": """
Create an engaging Instagram caption.

Requirements:
- Make it short, catchy, and engaging.
- Use suitable emojis.
- Add 5 to 8 relevant hashtags.
- Use line breaks where appropriate.
- Make the content suitable for Instagram users.
- Do not add unnecessary explanations.
""",

    "WhatsApp": """
Create a natural WhatsApp message.

Requirements:
- Use friendly, conversational language.
- Make it sound like a real person wrote it.
- Keep it direct and easy to understand.
- Use emojis only when appropriate.
- Do not include hashtags.
- Make it ready to send directly.
""",

    "Facebook": """
Create a Facebook post.

Requirements:
- Use natural and engaging language.
- Provide more context than a short Instagram caption.
- Use suitable emojis where appropriate.
- Add a few relevant hashtags when useful.
- Encourage genuine interaction when appropriate.
- Avoid unnecessary explanations.
""",

    "LinkedIn": """
Create a professional LinkedIn post.

Requirements:
- Use professional but natural language.
- Focus on professional learning, achievements,
  projects, ideas, or industry relevance as appropriate.
- Avoid exaggerated claims.
- Use paragraphs for readability.
- Add 3 to 5 relevant hashtags.
- Do not invent personal achievements or experiences.
""",

    "WordPress": """
Create a well-structured WordPress article.

Requirements:
- Include a suitable title.
- Use relevant headings and subheadings.
- Write informative paragraphs.
- Organize the information logically.
- Include an introduction and conclusion.
- Use bullet points when they improve readability.
- Match the article to the user's actual topic.
"""
}


# --------------------------------------------------
# FIND AN AVAILABLE CHAT MODEL
# --------------------------------------------------

def get_available_model():

    print("\nChecking models available to your Groq API key...")

    try:
        models = client.models.list()

        available_models = [
            model.id for model in models.data
        ]

        print("\n===== AVAILABLE MODELS =====")

        for model_name in available_models:
            print(model_name)

        print("============================\n")

        # Prefer these models if they appear in the API response.
        preferred_models = [
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
            "qwen/qwen3.8-27b"
        ]

        for model_name in preferred_models:
            if model_name in available_models:
                print("Selected model:", model_name)
                return model_name

        # If none of the preferred models is listed,
        # do not guess another model.
        raise RuntimeError(
            "No preferred text-generation model was found "
            "in the available-model list. Check the model names "
            "printed above."
        )

    except Exception as error:
        print("\nMODEL LIST ERROR:", str(error))
        raise


# --------------------------------------------------
# GENERATE CONTENT FOR ONE PLATFORM
# --------------------------------------------------

def generate_platform_content(user_request, platform):

    if not user_request or not user_request.strip():
        raise ValueError("Please enter a content request.")

    instructions = PLATFORM_INSTRUCTIONS.get(
        platform,
        """
        Create useful, clear, natural content based on
        the user's request and the selected platform.
        """
    )

    system_prompt = f"""
You are the AI content-generation engine of SocialMediaAI.

Your task is to generate original content based on the
user's actual request.

Selected platform: {platform}

Platform-specific instructions:
{instructions}

Important rules:
1. Understand the user's complete request.
2. Generate content relevant to that request.
3. Do not use fixed templates for every request.
4. Adapt the content to the selected platform.
5. Do not invent facts about the user.
6. Return the final content only.
7. Do not explain how you generated the content.
"""

    user_prompt = f"""
User's request:
{user_request}

Create the final content for {platform}.
Follow the platform-specific instructions.
"""

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            temperature=0.8,
            max_tokens=1200
        )

        content = response.choices[0].message.content

        if not content:
            raise RuntimeError(
                f"The AI returned empty content for {platform}."
            )

        return content.strip()

    except Exception as error:
        print(
            f"\nCONTENT GENERATION ERROR for {platform}: "
            f"{error}"
        )
        raise


# --------------------------------------------------
# GENERATE CONTENT FOR MULTIPLE PLATFORMS
# --------------------------------------------------

def generate_content(user_request, platforms):

    if not platforms:
        raise ValueError(
            "Please select at least one social media platform."
        )

    results = {}

    for platform in platforms:

        print(f"\nGenerating content for {platform}...")

        results[platform] = generate_platform_content(
            user_request,
            platform
        )

    return results


# --------------------------------------------------
# CHECK MODELS WHEN THIS FILE IS LOADED
# --------------------------------------------------

MODEL_NAME = get_available_model()

print("SocialMediaAI AI generator initialized successfully.")