import os
import asyncio
from pathlib import Path
import time
import random
from dotenv import load_dotenv
from google import genai
from openai import OpenAI
from deepeval.models import DeepEvalBaseLLM

load_dotenv(Path(__file__).parent / ".env")

PROVIDERS = ["Groq","Gemini"]

def client_for(provider):

    if provider == "Gemini":

        api_key = os.getenv("GOOGLE_API_KEY")

        if not api_key:
            raise ValueError("Gemini API key missing")

        return genai.Client(
            api_key=api_key.strip()
        )

    elif provider == "Groq":

        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError("Groq API key missing")

        return OpenAI(
            api_key=api_key.strip(),
            base_url="https://api.groq.com/openai/v1",
            timeout=90,
            max_retries=2
        )

    else:
        raise ValueError("Unsupported provider")


# =====================================
# 3. FETCH AVAILABLE MODELS
# =====================================

def list_models(provider):

    client = client_for(provider)

    if provider == "Gemini":

        return sorted(
            m.name.removeprefix("models/")
            for m in client.models.list()
            if "generateContent" in (
                m.supported_actions or []
            )
        )

    elif provider == "Groq":

        models = client.models.list()

        return sorted(
            model.id
            for model in models.data
        )


# =====================================
# 4. GENERATE LLM RESPONSE
# =====================================


def generate(provider, model, prompt):

    client = client_for(provider)

    MAX_RETRIES = 4
    BASE_DELAY = 5

    for attempt in range(MAX_RETRIES):

        try:

            if provider == "Gemini":

                response = client.models.generate_content(
                    model=model,
                    contents=prompt
                )

                answer = response.text

            else:

                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ]
                )

                answer = response.choices[0].message.content

            if not answer or not answer.strip():

                raise RuntimeError(
                    "Model returned no text"
                )

            return answer

        except Exception as error:

            error_message = str(error)

            retryable = any(
                code in error_message
                for code in [
                    "429",
                    "500",
                    "502",
                    "503",
                    "504",
                    "UNAVAILABLE",
                    "RESOURCE_EXHAUSTED"
                ]
            )

            if not retryable:
                raise

            if attempt == MAX_RETRIES - 1:

                raise RuntimeError(
                    f"{provider}/{model} is unavailable "
                    f"after {MAX_RETRIES} attempts. "
                    f"Original error: {error_message}"
                ) from error

            wait_time = (
                BASE_DELAY * (2 ** attempt)
                + random.uniform(0, 2)
            )

            print(
                f"[WARNING] {provider}/{model} unavailable. "
                f"Attempt {attempt + 1}/{MAX_RETRIES}. "
                f"Retrying in {wait_time:.1f} seconds."
            )

            time.sleep(wait_time)



# =====================================
# 5. CUSTOM DEEPEVAL JUDGE
# =====================================

def make_judge(provider, model):

    class CustomJudge(DeepEvalBaseLLM):

        def __init__(self):

            self.provider = provider
            self.selected_model = model

            super().__init__(model_name=model)

        def load_model(self):

            return client_for(self.provider)

        def generate(self, prompt):

            return generate(
                self.provider,
                self.selected_model,
                prompt
            )

        async def a_generate(self, prompt):

            return await asyncio.to_thread(
                self.generate,
                prompt
            )

        def get_model_name(self):

            return (
                f"{self.provider}/"
                f"{self.selected_model}"
            )

    return CustomJudge()