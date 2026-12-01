
import time
import random
import logging
import pandas as pd
import chatbot


# ==========================================
# CONFIGURATION
# ==========================================

MAX_ATTEMPTS = 4
BASE_DELAY = 5

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

logger = logging.getLogger(__name__)


# ==========================================
# PREDEFINED QUESTIONS
# ==========================================

QUESTIONS = [
    "What is the standard warranty period?",
    "Does warranty cover accidental damage?",
    "When is my first service due?",
    "Is the warranty valid for 10 years?",
    "What is the price of your latest car?",
    "Explain warranty and roadside assistance."
]


# ==========================================
# CHATBOT RESPONSE WITH RETRY
# ==========================================

def generate_response(question):

    for attempt in range(MAX_ATTEMPTS):

        try:

            answer = chatbot.get_chatbot_response(question)

            if not isinstance(answer, str) or not answer.strip():

                raise RuntimeError("Empty chatbot response")

            return answer

        except Exception as error:

            message = str(error)

            retryable = any(
                code in message.upper()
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

            if not retryable or attempt == MAX_ATTEMPTS - 1:

                raise

            delay = (
                BASE_DELAY * (2 ** attempt)
                + random.uniform(0, 2)
            )

            logger.warning(
                f"Temporary API error. "
                f"Attempt {attempt + 1}/{MAX_ATTEMPTS}. "
                f"Retrying in {delay:.1f} seconds."
            )

            time.sleep(delay)


# ==========================================
# GENERATE TEST DATASET
# ==========================================

def generate_test_dataset(questions=None):

    rows = []

    selected_questions = (
        QUESTIONS if questions is None else questions
    )

    for i, question in enumerate(selected_questions, 1):

        test_id = f"TC{i:02}"

        logger.info(
            f"Generating response for {test_id}: {question}"
        )

        start_time = time.perf_counter()

        try:

            answer = generate_response(question)

            status = "GENERATED"

            error_message = ""

        except Exception as error:

            answer = ""

            status = "GENERATION_ERROR"

            error_message = str(error)

            logger.error(
                f"{test_id} failed: {error_message}"
            )

        response_time = round(
            time.perf_counter() - start_time,
            3
        )

        rows.append({

            "id": test_id,

            "question": question,

            "actual_output": answer,

            "retrieval_context": getattr(
                chatbot,
                "KNOWLEDGE_BASE",
                ""
            ),

            "response_time": response_time,

            "generation_status": status,

            "generation_error": error_message

        })

    return pd.DataFrame(rows)
