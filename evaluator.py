
import json
import math
import statistics
import time
import pandas as pd

from deepeval.metrics import GEval

from deepeval.test_case import (
    LLMTestCase,
    LLMTestCaseParams
)

from settings.settings_manager import (
    DEFAULT_SETTINGS,
    load_settings,
    load_execution_settings
)


METRICS = list(DEFAULT_SETTINGS.keys())


# ==========================================
# 1. CREATE DYNAMIC GEVAL METRIC
# ==========================================

def create_metric(config, judge):

    evaluation_params = [
        LLMTestCaseParams[param]
        for param in config["evaluation_params"]
    ]

    return GEval(

        name=config["name"],

        evaluation_steps=config["evaluation_steps"],

        evaluation_params=evaluation_params,

        threshold=float(config["threshold"]),

        model=judge,

        async_mode=False
    )


# ==========================================
# 2. NORMALIZE RETRIEVAL CONTEXT
# ==========================================

def normalize_context(value):

    if value is None:
        return None

    if isinstance(value, list):

        return [
            str(item).strip()
            for item in value
            if str(item).strip()
        ] or None

    if not str(value).strip():
        return None

    try:

        parsed = json.loads(str(value))

        if isinstance(parsed, list):

            return [
                str(item).strip()
                for item in parsed
                if str(item).strip()
            ] or None

    except (ValueError, TypeError):

        pass

    return [str(value).strip()]


# ==========================================
# 3. REPEATED METRIC EXECUTION
# ==========================================

def evaluate_repeatedly(
    config,
    judge,
    test_case,
    execution_settings,
    run_outputs=None
):

    number_of_runs = int(
        execution_settings["number_of_runs"]
    )

    threshold = float(

        execution_settings["common_threshold"]

        if execution_settings["use_common_threshold"]

        else config["threshold"]
    )

    metric_config = dict(config)

    metric_config["threshold"] = threshold

    scores = []

    run_details = []

    start_time = time.perf_counter()


    # --------------------------------------
    # EXECUTE EACH METRIC MULTIPLE TIMES
    # --------------------------------------

    for run in range(1, number_of_runs + 1):

        output = (run_outputs[run - 1] if run_outputs is not None else
                  {"actual_output": test_case.actual_output, "generation_error": ""})
        answer = output.get("actual_output", "")
        try:
            if not answer.strip():
                raise ValueError(output.get("generation_error") or "No chatbot response generated")
            current_case = LLMTestCase(input=test_case.input, actual_output=answer,
                expected_output=test_case.expected_output, retrieval_context=test_case.retrieval_context)
            metric = create_metric(
                metric_config,
                judge
            )

            metric.measure(current_case)

            if metric.score is None:

                raise ValueError(
                    "Evaluator returned no score."
                )

            score = float(metric.score)

            if not math.isfinite(score) or not 0 <= score <= 1:

                raise ValueError(
                    "Invalid evaluation score."
                )

            scores.append(score)

            run_details.append({

                "run": run,
                "actual_output": answer,
                "generation_error": output.get("generation_error", ""),

                "score": score,

                "status": (
                    "PASS"
                    if score >= threshold
                    else "FAIL"
                ),

                "reason": metric.reason
            })

        except Exception as error:

            run_details.append({

                "run": run,
                "actual_output": answer,
                "generation_error": output.get("generation_error", ""),

                "score": None,

                "status": "ERROR",

                "reason": str(error)
            })


    # --------------------------------------
    # CALCULATE AVERAGE SCORE
    # --------------------------------------

    average_score = (

        statistics.mean(scores)

        if scores

        else None
    )

    successful_runs = len(scores)

    failed_runs = (
        number_of_runs - successful_runs
    )

    passed_runs = sum(
        score >= threshold
        for score in scores
    )




    # --------------------------------------
    # FINAL PASS / FAIL
    # --------------------------------------

    if successful_runs == 0:

        final_status = "ERROR"

    elif successful_runs < number_of_runs:

        final_status = "INCOMPLETE"

    elif average_score >= threshold:

        final_status = "PASS"

    else:

        final_status = "FAIL"


    # --------------------------------------
    # PREPARE FINAL RESULT
    # --------------------------------------

    result = {

        "score": average_score,

        "average_score": average_score,

        "threshold": threshold,

        "status": final_status,

        "total_runs": number_of_runs,

        "successful_runs": successful_runs,

        "failed_runs": failed_runs,

        "passed_runs": passed_runs,

        "minimum_score": (
            min(scores) if scores else None
        ),

        "maximum_score": (
            max(scores) if scores else None
        ),


        "pass_rate": (
            round(
                passed_runs / successful_runs * 100,
                2
            )
            if successful_runs
            else None
        ),

        "aggregation_method": "mean",

        "execution_time": round(
            time.perf_counter() - start_time,
            3
        ),

        "reason": " | ".join(

            f"Run {item['run']}: {item['reason']}"

            for item in run_details
        ),

        "execution_details": json.dumps(
            run_details,
            default=str
        )
    }


    # --------------------------------------
    # STORE INDIVIDUAL RUN SCORES
    # --------------------------------------

    for item in run_details:

        run = item["run"]

        result[f"run_{run}_actual_output"] = item["actual_output"]
        result[f"run_{run}_score"] = item["score"]

        result[f"run_{run}_status"] = item["status"]

    return result


# ==========================================
# 4. EVALUATE DATASET
# ==========================================

def evaluate_dataset(
    df,
    judge,
    judge_label,
    settings=None,
    execution_settings=None
):

    if settings is None:

        settings = load_settings()

    if execution_settings is None:

        execution_settings = (
            load_execution_settings()
        )

    results = []

    selected_metrics = {

        key: config

        for key, config in settings.items()

        if config["enabled"]
    }

    required_columns = {
        "question",
        "actual_output"
    }

    if not required_columns.issubset(df.columns):

        raise ValueError(
            "Dataset requires question and actual_output."
        )

    for _, row in df.fillna("").iterrows():

        question = str(
            row.get("question", "")
        ).strip()

        actual_output = str(
            row.get("actual_output", "")
        ).strip()

        expected_output = str(
            row.get("expected_output", "")
        ).strip()

        retrieval_context = normalize_context(
            row.get("retrieval_context", "")
        )

        raw_outputs = row.get("run_outputs", "")
        run_outputs = json.loads(raw_outputs) if raw_outputs else None
        if run_outputs is not None and len(run_outputs) != int(execution_settings["number_of_runs"]):
            raise ValueError("Generated response count does not match configured runs")
        for metric_key, config in selected_metrics.items():

            threshold = float(

                execution_settings["common_threshold"]

                if execution_settings["use_common_threshold"]

                else config["threshold"]
            )

            params = config["evaluation_params"]

            result = {

                "id": row.get("id", ""),

                "question": question,

                "actual_output": actual_output,

                "expected_output": expected_output,

                "metric": config["name"],

                "evaluator": judge_label,

                "threshold": threshold,

                "score": None,

                "average_score": None,

                "status": "NOT_EVALUATED",

                "reason": "",

                "basis": "judge assessment",

                "total_runs": (
                    execution_settings["number_of_runs"]
                ),

                "successful_runs": 0,

                "failed_runs": 0,

                "evaluation_steps": json.dumps(
                    config["evaluation_steps"]
                ),

                "evaluation_params": json.dumps(
                    params
                )
            }

            try:

                # --------------------------
                # VALIDATE TEST CASE
                # --------------------------

                if not question or (not actual_output and run_outputs is None):

                    result["reason"] = (
                        "Question is missing." if not question else "No actual output or independent run outputs received. Check app.py generation and evaluator version."
                    )

                    results.append(result)

                    continue

                if (
                    "EXPECTED_OUTPUT" in params
                    and not expected_output
                ):

                    result["reason"] = (
                        "Expected output is required."
                    )

                    results.append(result)

                    continue

                if (
                    "RETRIEVAL_CONTEXT" in params
                    and not retrieval_context
                ):

                    result["reason"] = (
                        "Retrieval context is required."
                    )

                    results.append(result)

                    continue

                if "RETRIEVAL_CONTEXT" in params:

                    result["basis"] = "trusted context"

                elif "EXPECTED_OUTPUT" in params:

                    result["basis"] = "expected output"


                # --------------------------
                # CREATE TEST CASE
                # --------------------------

                test_case = LLMTestCase(

                    input=question,

                    actual_output=actual_output or "Pending independent response",

                    expected_output=expected_output or None,

                    retrieval_context=retrieval_context
                )


                # --------------------------
                # REPEATED EVALUATION
                # --------------------------

                repeated_result = evaluate_repeatedly(

                    config=config,

                    judge=judge,

                    test_case=test_case,

                    execution_settings=execution_settings,
                    run_outputs=run_outputs
                )

                result.update(repeated_result)
                if run_outputs is not None:
                    result["actual_output"] = "See individual run outputs"

            except Exception as error:

                result["status"] = "ERROR"

                result["reason"] = str(error)

            results.append(result)

    return pd.DataFrame(results)
