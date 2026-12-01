
import os
from model_factory import generate


# =====================================
# 1. CHATBOT CONFIGURATION
# =====================================

PROVIDER = "Groq"

MODEL = os.getenv(
    "CHATBOT_MODEL",
    "allam-2-7b"
)


# =====================================
# 2. KNOWLEDGE BASE
# =====================================

KNOWLEDGE_BASE = """
Company: AutoAssist Motors (Fictional)

Warranty:
- Standard warranty: 3 years or 100,000 km,
  whichever comes first.
- Accidental damage is not covered.

Servicing:
- First service: 1,000 km or 30 days.
- Regular service: 10,000 km or 12 months.

Insurance:
- Comprehensive insurance covers eligible
  accidental damage subject to policy terms.

Roadside Assistance:
- Available 24/7.
- Free for the first 3 years.

Refund:
- Refunds are processed within 7 working days.
"""


# =====================================
# 3. SYSTEM PROMPT
# =====================================

SYSTEM_PROMPT = """
You are AutoAssist AI, an automobile
customer support assistant.

Answer using the provided knowledge base.
Do not invent information.
If information is unavailable, say so.
Keep responses professional and relevant.
"""


# =====================================
# 4. GENERATE CHATBOT RESPONSE
# =====================================

def get_chatbot_response(question):

    if not isinstance(question, str) or not question.strip():

        raise ValueError("Question cannot be empty")

    prompt = f"""
    {SYSTEM_PROMPT}

    Knowledge Base:
    {KNOWLEDGE_BASE}

    Customer Question:
    {question}
    """

    answer = generate(
        provider=PROVIDER,
        model=MODEL,
        prompt=prompt
    )

    return answer


# =====================================
# 5. INDEPENDENT CHATBOT TEST
# =====================================

if __name__ == "__main__":

    question = "What is the standard warranty?"

    print("Provider:", PROVIDER)

    print("Model:", MODEL)

    print("Question:", question)

    try:

        answer = get_chatbot_response(question)

        print("Chatbot Response:", answer)

    except Exception as error:

        print("Chatbot Error:", error)
