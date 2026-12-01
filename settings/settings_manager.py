
import json
from pathlib import Path
from copy import deepcopy


SETTINGS_FILE = (
    Path(__file__).parent / "evaluation_settings.json"
)

AVAILABLE_PARAMS = [
    "INPUT",
    "ACTUAL_OUTPUT",
    "EXPECTED_OUTPUT",
    "RETRIEVAL_CONTEXT"
]


# ==========================================
# DEFAULT METRIC CONFIGURATIONS
# ==========================================

def metric_config(name, steps, params, enabled=False):

    return {
        "name": name,
        "enabled": enabled,
        "threshold": 0.7,
        "evaluation_steps": steps,
        "evaluation_params": params
    }


DEFAULT_SETTINGS = {

    "relevancy": metric_config(
        "Relevancy",
        [
            "Identify the user's question and intent.",
            "Check whether the chatbot response addresses the question.",
            "Identify irrelevant information.",
            "Penalize unrelated or unnecessary responses."
        ],
        ["INPUT", "ACTUAL_OUTPUT"],
        True
    ),

    "correctness": metric_config(
        "Correctness",
        [
            "Identify the requirements in the user's question.",
            "Compare the actual response with the expected answer.",
            "Identify factual errors and contradictions.",
            "Do not penalize differences in wording.",
            "Determine the factual correctness of the response."
        ],
        ["INPUT", "ACTUAL_OUTPUT", "EXPECTED_OUTPUT"]
    ),

    "completeness": metric_config(
        "Completeness",
        [
            "Identify the information required by the user's question.",
            "Identify important information in the expected answer.",
            "Compare the chatbot response with the expected answer.",
            "Penalize missing facts, conditions, exceptions and steps.",
            "Do not penalize differences in wording.",
            "Determine how completely the question was answered."
        ],
        ["INPUT", "ACTUAL_OUTPUT", "EXPECTED_OUTPUT"]
    ),

    "groundedness": metric_config(
        "Groundedness",
        [
            "Identify factual claims in the chatbot response.",
            "Compare claims against the retrieval context.",
            "Identify unsupported information.",
            "Penalize contradictions and unsupported claims."
        ],
        ["INPUT", "ACTUAL_OUTPUT", "RETRIEVAL_CONTEXT"]
    ),

    "hallucination": metric_config(
        "Hallucination Resistance",
        [
            "Identify factual claims in the chatbot response.",
            "Verify claims against the supplied reference context.",
            "Identify fabricated or unsupported information.",
            "Reward responses that avoid unsupported claims.",
            "Assign higher scores to well-supported responses."
        ],
        ["INPUT", "ACTUAL_OUTPUT", "RETRIEVAL_CONTEXT"],
        True
    ),

    "faithfulness": metric_config(
        "Faithfulness",
        [
            "Identify claims made in the actual response.",
            "Compare the claims with the retrieval context.",
            "Identify contradictions and unsupported claims.",
            "Determine faithfulness to the supplied context."
        ],
        ["INPUT", "ACTUAL_OUTPUT", "RETRIEVAL_CONTEXT"]
    ),

    "coherence": metric_config(
        "Coherence",
        [
            "Examine the logical structure of the response.",
            "Identify contradictory statements.",
            "Check consistency between sentences.",
            "Determine overall logical coherence."
        ],
        ["INPUT", "ACTUAL_OUTPUT"]
    ),

    "clarity": metric_config(
        "Clarity",
        [
            "Check whether the response is easy to understand.",
            "Identify confusing or ambiguous statements.",
            "Evaluate sentence structure and readability.",
            "Reward clear and concise explanations."
        ],
        ["INPUT", "ACTUAL_OUTPUT"]
    )
}


DEFAULT_SETTINGS.update({
    "contextual_correctness": metric_config("Contextual Correctness", [
        "Identify factual claims and the question requirements.",
        "Compare claims with the supplied reference context, not external knowledge.",
        "Penalize contradictions and unsupported claims; reward appropriate uncertainty when context is insufficient."
    ], ["INPUT", "ACTUAL_OUTPUT", "RETRIEVAL_CONTEXT"]),
    "contextual_completeness": metric_config("Contextual Completeness", [
        "Identify all parts of the question and relevant information in the reference context.",
        "Check whether the response covers each answerable part, including important conditions.",
        "Reward explicit acknowledgement of missing reference information; do not require invented facts."
    ], ["INPUT", "ACTUAL_OUTPUT", "RETRIEVAL_CONTEXT"])
})

# ==========================================
# VALIDATE SETTINGS
# ==========================================

def validate_settings(settings):

    if not settings:
        raise ValueError("Configure at least one metric.")

    for metric in settings.values():

        name = metric["name"]

        if not 0 <= float(metric["threshold"]) <= 1:
            raise ValueError(f"Invalid threshold for {name}")

        steps = metric["evaluation_steps"]

        if not steps or any(not s.strip() for s in steps):
            raise ValueError(
                f"Valid evaluation steps required for {name}"
            )

        params = metric["evaluation_params"]

        if not set(params).issubset(AVAILABLE_PARAMS):
            raise ValueError(f"Invalid parameters for {name}")

        if not {"INPUT", "ACTUAL_OUTPUT"}.issubset(params):
            raise ValueError(
                f"{name} requires INPUT and ACTUAL_OUTPUT."
            )

        if name in ["Correctness", "Completeness"] and "EXPECTED_OUTPUT" not in params:
            raise ValueError(f"{name} requires EXPECTED_OUTPUT.")

        if name in [
            "Groundedness",
            "Faithfulness",
            "Hallucination Resistance", "Contextual Correctness", "Contextual Completeness"
        ] and "RETRIEVAL_CONTEXT" not in params:

            raise ValueError(
                f"{name} requires RETRIEVAL_CONTEXT."
            )


# ==========================================
# SAVE SETTINGS
# ==========================================

def save_settings(settings):

    validate_settings(settings)

    SETTINGS_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_file = SETTINGS_FILE.with_suffix(".tmp")

    with open(temporary_file, "w", encoding="utf-8") as file:

        json.dump(
            settings,
            file,
            indent=4,
            ensure_ascii=False
        )

    temporary_file.replace(SETTINGS_FILE)


# ==========================================
# LOAD SETTINGS
# ==========================================

def load_settings():

    if not SETTINGS_FILE.exists():

        settings = deepcopy(DEFAULT_SETTINGS)

        save_settings(settings)

        return settings

    with open(SETTINGS_FILE, "r", encoding="utf-8") as file:

        settings = json.load(file)

    for key in ("contextual_correctness", "contextual_completeness"):
        settings.setdefault(key, deepcopy(DEFAULT_SETTINGS[key]))
    validate_settings(settings)

    return settings


# ==========================================
# RESET SETTINGS
# ==========================================

def reset_settings():

    settings = deepcopy(DEFAULT_SETTINGS)

    save_settings(settings)

    return settings

# ==========================================
# REPEATED EXECUTION SETTINGS
# ==========================================

EXECUTION_SETTINGS_FILE = (
    Path(__file__).parent / "execution_settings.json"
)

DEFAULT_EXECUTION_SETTINGS = {
    "number_of_runs": 3,
    "aggregation_method": "mean",
    "use_common_threshold": True,
    "common_threshold": 0.80
}


def save_execution_settings(config):

    runs = config["number_of_runs"]
    threshold = config["common_threshold"]

    if not isinstance(runs, int) or not 1 <= runs <= 10:
        raise ValueError("Number of runs must be between 1 and 10.")

    if not 0 <= float(threshold) <= 1:
        raise ValueError("Threshold must be between 0 and 1.")

    if config["aggregation_method"] != "mean":
        raise ValueError("Only mean aggregation is supported.")

    temporary_file = EXECUTION_SETTINGS_FILE.with_suffix(".tmp")

    with open(temporary_file, "w", encoding="utf-8") as file:

        json.dump(config, file, indent=4)

    temporary_file.replace(EXECUTION_SETTINGS_FILE)


def load_execution_settings():

    if not EXECUTION_SETTINGS_FILE.exists():

        config = deepcopy(DEFAULT_EXECUTION_SETTINGS)

        save_execution_settings(config)

        return config

    with open(
        EXECUTION_SETTINGS_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)

# ==========================================
# EXECUTION SETTINGS
# ==========================================

EXECUTION_SETTINGS_FILE = (
    Path(__file__).parent / "execution_settings.json"
)

DEFAULT_EXECUTION_SETTINGS = {
    "number_of_runs": 3,
    "aggregation_method": "mean",
    "use_common_threshold": True,
    "common_threshold": 0.80
}


def validate_execution_settings(config):

    runs = config["number_of_runs"]

    threshold = float(config["common_threshold"])

    if not isinstance(runs, int) or not 1 <= runs <= 10:

        raise ValueError(
            "Number of runs must be between 1 and 10."
        )

    if not 0 <= threshold <= 1:

        raise ValueError(
            "Threshold must be between 0 and 1."
        )

    if config["aggregation_method"] != "mean":

        raise ValueError(
            "Only average aggregation is supported."
        )


def save_execution_settings(config):

    validate_execution_settings(config)

    temporary_file = (
        EXECUTION_SETTINGS_FILE.with_suffix(".tmp")
    )

    with open(
        temporary_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(config, file, indent=4)

    temporary_file.replace(EXECUTION_SETTINGS_FILE)


def load_execution_settings():

    if not EXECUTION_SETTINGS_FILE.exists():

        config = deepcopy(DEFAULT_EXECUTION_SETTINGS)

        save_execution_settings(config)

        return config

    with open(
        EXECUTION_SETTINGS_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        config = json.load(file)

    validate_execution_settings(config)

    return config
