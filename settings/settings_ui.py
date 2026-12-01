
import streamlit as st
from copy import deepcopy

from settings.settings_manager import (
    DEFAULT_SETTINGS,
    AVAILABLE_PARAMS,
    save_settings,
    validate_settings,
    DEFAULT_EXECUTION_SETTINGS,
    load_execution_settings,
    save_execution_settings
)


# ==========================================
# EVALUATION SETTINGS DIALOG
# ==========================================

@st.dialog("Evaluation Settings", width="large")
def show_settings():

    st.caption(
        "Configure evaluation metrics, custom GEval "
        "execution steps, repeated executions and thresholds."
    )

    if "execution_settings" not in st.session_state:

        st.session_state.execution_settings = (
            load_execution_settings()
        )

    draft = deepcopy(
        st.session_state.evaluation_settings
    )

    execution_config = deepcopy(
        st.session_state.execution_settings
    )

    # Use a new widget version after apply, reset or cancel
    version = st.session_state.get(
        "settings_widget_version", 0
    )

    def widget_key(name):

        return f"settings_{version}_{name}"


    # ==========================================
    # 1. SELECT METRICS
    # ==========================================

    st.info("Select test cases and metrics on the main dashboard. Configure how metrics are evaluated here.")

    # ==========================================
    # 2. EXECUTION SETTINGS
    # ==========================================

    st.subheader("1. Scoring and execution")

    execution_config["number_of_runs"] = st.number_input(

        "Number of executions per metric",

        min_value=1,

        max_value=10,

        value=int(
            execution_config["number_of_runs"]
        ),

        step=1,

        key=widget_key("execution_runs")
    )

    st.caption(
        "Each selected metric will be evaluated "
        "multiple times for the same chatbot response."
    )

    st.caption("Aggregation: arithmetic mean of repeated scores.")

    execution_config["aggregation_method"] = "mean"


    # ------------------------------------------
    # COMMON THRESHOLD
    # ------------------------------------------

    execution_config["use_common_threshold"] = st.checkbox(

        "Use common threshold for all metrics",

        value=execution_config["use_common_threshold"],

        key=widget_key("use_common_threshold")
    )

    if execution_config["use_common_threshold"]:

        execution_config["common_threshold"] = st.number_input(

            "Common Passing Threshold",

            min_value=0.0,

            max_value=1.0,

            value=float(
                execution_config["common_threshold"]
            ),

            step=0.01,

            format="%.2f",

            key=widget_key("common_threshold")
        )

        st.info(
            "The average score of each metric will be "
            "compared against this common threshold. "
            "Individual metric thresholds will be overridden."
        )

    else:

        st.caption(
            "Each metric will use its own configured threshold."
        )


    # ------------------------------------------
    # TOTAL EXECUTIONS
    # ------------------------------------------

    st.divider()

    # ==========================================
    # 3. CUSTOMIZE GEVAL CONFIGURATION
    # ==========================================

    st.subheader("2. Advanced metric configuration")

    additions_key = widget_key("custom_additions")
    draft.update(deepcopy(st.session_state.get(additions_key, {})))
    with st.expander("Create custom metric"):
        custom_name = st.text_input("Metric name", key=widget_key("custom_name"))
        if st.button("Add custom metric", key=widget_key("add_custom")):
            name = custom_name.strip()
            if not name or any(c["name"].casefold() == name.casefold() for c in draft.values()):
                st.error("Enter a unique, non-empty metric name.")
            else:
                import uuid
                key = "custom_" + uuid.uuid4().hex
                config = {"name": name, "enabled": False, "threshold": 0.7,
                          "evaluation_params": ["INPUT", "ACTUAL_OUTPUT"],
                          "evaluation_steps": ["Evaluate the response against the metric criteria."]}
                st.session_state.setdefault(additions_key, {})[key] = config
                draft[key] = deepcopy(config)
                st.success("Metric added. Edit its criteria below before applying settings.")


    for key in draft:

        config = draft[key]

        with st.expander(
            config["name"],
            expanded=False
        ):

            # ----------------------------------
            # EVALUATION PARAMETERS
            # ----------------------------------

            st.markdown("**Evaluation Parameters**")

            config["evaluation_params"] = st.multiselect(

                "Select evaluation parameters",

                options=AVAILABLE_PARAMS,
                format_func=lambda p: {"INPUT": "User question (INPUT)", "ACTUAL_OUTPUT": "Chatbot answer (ACTUAL_OUTPUT)", "EXPECTED_OUTPUT": "Reference answer (EXPECTED_OUTPUT)", "RETRIEVAL_CONTEXT": "Knowledge context (RETRIEVAL_CONTEXT)"}.get(p, p),

                default=config["evaluation_params"],

                key=widget_key(f"params_{key}")
            )


            # ----------------------------------
            # CUSTOM GEVAL EXECUTION STEPS
            # ----------------------------------

            st.markdown("**Custom GEval Execution Steps**")

            st.caption(
                "Enter one evaluation instruction per line. "
                "Instructions will be passed to GEval "
                "in the specified order."
            )

            steps_text = st.text_area(

                "Execution steps",

                value="\n".join(
                    config["evaluation_steps"]
                ),

                height=150,

                key=widget_key(f"steps_{key}")
            )

            config["evaluation_steps"] = [

                step.strip()

                for step in steps_text.splitlines()

                if step.strip()
            ]


            # ----------------------------------
            # THRESHOLD CONFIGURATION
            # ----------------------------------

            st.markdown("**Passing Threshold**")

            if execution_config["use_common_threshold"]:

                applied_threshold = float(
                    execution_config["common_threshold"]
                )

                st.caption(f"Applied common threshold: {applied_threshold:.2f}")

                st.caption(
                    "Controlled by the common threshold "
                    "in Execution Settings."
                )

            else:

                config["threshold"] = st.number_input(

                    "Individual Passing Threshold",

                    min_value=0.0,

                    max_value=1.0,

                    value=float(config["threshold"]),

                    step=0.01,

                    format="%.2f",

                    key=widget_key(f"threshold_{key}")
                )

                applied_threshold = float(
                    config["threshold"]
                )

            st.caption(
                "Higher scores indicate better performance."
            )


            # ----------------------------------
            # GEVAL CONFIGURATION PREVIEW
            # ----------------------------------

            st.markdown("**GEval Configuration Preview**")

            params_preview = ",\n        ".join(

                f"LLMTestCaseParams.{param}"

                for param in config["evaluation_params"]
            )

            st.code(

                f"GEval(\n"
                f"    name={config['name']!r},\n"
                f"    evaluation_steps="
                f"{config['evaluation_steps']!r},\n"
                f"    evaluation_params=[\n"
                f"        {params_preview}\n"
                f"    ],\n"
                f"    threshold={applied_threshold},\n"
                f"    model=judge,\n"
                f"    async_mode=False\n"
                f")",

                language="python"
            )


            # ----------------------------------
            # REPEATED EXECUTION PREVIEW
            # ----------------------------------

            st.caption(

                f"Executions: "
                f"{execution_config['number_of_runs']} | "

                f"Aggregation: Average | "

                f"Final Threshold: "
                f"{applied_threshold:.2f}"
            )

    st.divider()


    # ==========================================
    # 4. APPLY / RESET / CANCEL
    # ==========================================

    col1, col2, col3 = st.columns([2, 1, 1])


    # ------------------------------------------
    # APPLY SETTINGS
    # ------------------------------------------

    with col1:

        if st.button(

            "Apply to Evaluation",

            type="primary",

            use_container_width=True,


        ):

            try:

                # Validate before saving
                validate_settings(draft)

                save_execution_settings(
                    execution_config
                )

                save_settings(draft)

                # Update active settings
                st.session_state.evaluation_settings = (
                    draft
                )

                st.session_state.execution_settings = (
                    execution_config
                )

                # Remove outdated evaluation results
                st.session_state.pop("report", None)

                # Refresh widget values
                st.session_state.settings_widget_version = (
                    version + 1
                )

                st.session_state.settings_message = (
                    "Evaluation and execution settings "
                    "applied successfully."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Unable to apply settings: {error}"
                )


    # ------------------------------------------
    # RESET DEFAULT SETTINGS
    # ------------------------------------------

    with col2:

        if st.button(

            "Reset Defaults",

            use_container_width=True
        ):

            try:

                defaults = deepcopy(
                    DEFAULT_SETTINGS
                )

                execution_defaults = deepcopy(
                    DEFAULT_EXECUTION_SETTINGS
                )

                save_settings(defaults)

                save_execution_settings(
                    execution_defaults
                )

                st.session_state.evaluation_settings = (
                    defaults
                )

                st.session_state.execution_settings = (
                    execution_defaults
                )

                st.session_state.pop("report", None)

                st.session_state.settings_widget_version = (
                    version + 1
                )

                st.session_state.settings_message = (
                    "Default settings restored successfully."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Unable to reset settings: {error}"
                )


    # ------------------------------------------
    # CANCEL SETTINGS
    # ------------------------------------------

    with col3:

        if st.button(

            "Cancel",

            use_container_width=True
        ):

            st.session_state.settings_widget_version = (
                version + 1
            )

            st.rerun()
