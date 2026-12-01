from html_report import generate_html_report
import streamlit.components.v1 as components
import streamlit as st
import pandas as pd


from evaluator import evaluate_dataset

from model_factory import (
    PROVIDERS,
    list_models,
    make_judge
)

from test_chatbot import generate_test_dataset

from guardrails.engine import audit

from security.runner import run_security

from settings.settings_manager import (
    load_settings,
    load_execution_settings
)

from settings.settings_ui import show_settings


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI Evaluation Studio",
    layout="wide",
    initial_sidebar_state="expanded"
)


st.markdown("""
<style>
.block-container {max-width: 1440px; padding-top: 2.5rem; padding-bottom: 3rem;}
[data-testid="stMetric"] {border: 1px solid #dce5ed; border-radius: 12px; padding: 14px; background: #ffffff;}
[data-testid="stSidebar"] {border-right: 1px solid #dce5ed;}
.stButton button, .stDownloadButton button {border-radius: 8px; min-height: 42px;}
[data-testid="stTabs"] button {font-weight: 600;}
</style>
""", unsafe_allow_html=True)

# ==========================================
# LOAD EVALUATION SETTINGS
# ==========================================

if "evaluation_settings" not in st.session_state:

    try:

        st.session_state.evaluation_settings = load_settings()

    except Exception as error:

        st.error(f"Unable to load settings: {error}")

        st.stop()
if "execution_settings" not in st.session_state:

    try:
        st.session_state.execution_settings = load_execution_settings()
    except Exception as error:
        st.error(f"Unable to load execution settings: {error}")
        st.stop()


# ==========================================
# HEADER AND SETTINGS BUTTON
# ==========================================

header_col, settings_col = st.columns([5, 1])

with header_col:

    st.title("AI Evaluation Studio")

    st.caption(
        "QUALITY ENGINEERING  /  Chatbot evaluation workspace"
    )

with settings_col:

    st.write("")

    if st.button(
        "Settings",
        use_container_width=True
    ):

        show_settings()


if "settings_message" in st.session_state:

    st.success(
        st.session_state.pop("settings_message")
    )


# ==========================================
# ACTIVE SETTINGS
# ==========================================
settings = st.session_state.evaluation_settings

execution_settings = st.session_state.execution_settings

selected = [

    key

    for key, config in settings.items()

    if config["enabled"]
]


# ==========================================
# APPLICATION TABS
# ==========================================

quality, security, guards = st.tabs([

    "Chatbot & Evaluation",

    "Security / Red Teaming",

    "Guardrails"
])


# ==========================================
# DATASET UPLOAD
# ==========================================

st.sidebar.header("Workspace")
st.sidebar.caption("Upload a CSV for evaluation or guardrail audits.")

def clear_report():
    st.session_state.pop("report", None)

def clear_upload_results():
    clear_report()
    st.session_state.pop("guards", None)

file = st.sidebar.file_uploader(
    "Upload evaluation CSV", type=["csv"], key="csv_upload",
    on_change=clear_upload_results
)
df = pd.DataFrame()
if file is None:
    st.sidebar.info("No CSV uploaded. Automatic and live testing remain available.")
else:
    try:
        file.seek(0)
        uploaded = pd.read_csv(file)
        missing = {"question", "actual_output"} - set(uploaded.columns)
        if missing:
            st.sidebar.error("Missing columns: " + ", ".join(sorted(missing)))
        elif uploaded.empty:
            st.sidebar.warning("The uploaded CSV is empty.")
        else:
            df = uploaded
            if "id" not in df.columns:
                df.insert(0, "id", [f"TC{i:02}" for i in range(1, len(df)+1)])
            st.sidebar.success(f"Loaded: {file.name}")
            st.sidebar.metric("Test cases loaded", len(df))
    except Exception as error:
        st.sidebar.error(f"Unable to read CSV: {error}")


# ==========================================
# CHATBOT EVALUATION
# ==========================================

with quality:

    st.subheader("1. Choose testing mode")
    mode = st.radio(

        "Evaluation Mode",

        [
            "Automatic chatbot tests",
            "Live chatbot",
            "CSV dataset"
        ],
        horizontal=True,
        key="evaluation_mode",
        on_change=clear_report
    )

    with st.expander("2. Evaluator model", expanded=True):
        # --------------------------------------
        # EVALUATOR PROVIDERS
        # --------------------------------------

        providers = st.multiselect(

            "Select evaluator providers",

            PROVIDERS,

            default=[],

            key="judge_providers_groq"
        )

        models = {}

        for provider in providers:

            if st.button(

                "Fetch " + provider + " models",

                key="fetch_" + provider
            ):

                try:

                    st.session_state[
                        "models_" + provider
                    ] = list_models(provider)

                except Exception as error:

                    st.error(str(error))

            options = st.session_state.get(

                "models_" + provider,

                []
            )

            if options:

                models[provider] = st.selectbox(

                    provider + " model",

                    options
                )

            else:

                models[provider] = st.text_input(

                    provider + " model ID",

                    value=(
                        "gemini-3.1-flash-lite"
                        if provider == "Gemini"
                        else ""
                    )
                )

    # --------------------------------------
    # DISPLAY APPLIED SETTINGS
    # --------------------------------------

    st.subheader("3. Evaluation configuration")
    c1, c2, c3 = st.columns(3)
    c1.metric("Selected metrics", len(selected))
    c2.metric("Runs per metric", execution_settings["number_of_runs"])
    c3.metric("Passing threshold", f"{execution_settings['common_threshold']:.2f}" if execution_settings["use_common_threshold"] else "Per metric")

    
    configuration = [

        {
            "Metric": settings[key]["name"],

            "Threshold": (

                execution_settings["common_threshold"]

                if execution_settings["use_common_threshold"]

                else settings[key]["threshold"]
            ),

            "Execution Steps": len(
                settings[key]["evaluation_steps"]
            ),

            "Number of Runs": (
                execution_settings["number_of_runs"]
            ),

            "Aggregation": "Average"
        }

        for key in selected
    ]

    if configuration:

        with st.expander("View applied metric configuration"):
            st.dataframe(

            pd.DataFrame(configuration),

            hide_index=True,

            use_container_width=True
        )

    else:

        st.warning(
            "No metrics selected. Open Settings."
        )

    st.caption(
        "To modify metrics, execution steps or thresholds, "
        "use the Settings button."
    )

    # --------------------------------------
    # GENERATE CHATBOT RESPONSES
    # --------------------------------------

    st.subheader("4. Prepare test dataset")
    if mode != "CSV dataset":

        question = (

            st.text_input("Chat with your chatbot", key="live_question", on_change=clear_report)

            if mode == "Live chatbot"

            else None
        )

        if st.button(

            "Generate chatbot responses",

            disabled=(
                mode == "Live chatbot"
                and not question
            )
        ):

            st.session_state.pop("report", None)

            st.session_state.pop("generated", None)

            try:

                with st.spinner(
                    "Generating chatbot responses..."
                ):

                    st.session_state.generated = (
                        generate_test_dataset(
                            [question] if question else None
                        )
                    )

                st.session_state.generated_source = (mode, question)
            except Exception as error:

                st.error(str(error))

        target = st.session_state.get("generated", pd.DataFrame()) if st.session_state.get("generated_source") == (mode, question) else pd.DataFrame()

    else:

        target = df
        if target.empty:
            st.info("Upload a valid CSV from the sidebar to continue.")
        else:
            st.caption(f"Active dataset: {file.name}")

    # --------------------------------------
    # DISPLAY TEST DATASET
    # --------------------------------------

    if not target.empty:

        st.success(f"{len(target)} test cases ready")
        with st.expander("Preview test dataset"):
            st.dataframe(

            target,

            use_container_width=True
        )

    # --------------------------------------
    # EXECUTE EVALUATION
    # --------------------------------------

    st.subheader("5. Run evaluation")
    st.caption(f"Planned metric executions: {len(target) * len(selected) * execution_settings['number_of_runs'] * len(providers)}")
    if st.button(

        "Run Evaluation",

        type="primary",

        disabled=(

            target.empty

            or not selected

            or not providers

            or not all(str(model).strip() for model in models.values())
        )
    ):

        st.session_state.pop("report", None)

        reports = []

        for provider, model in models.items():

            try:

                with st.spinner(

                    f"Evaluating with {provider}..."
                ):

                    judge = make_judge(
                        provider,
                        model
                    )

                    report = evaluate_dataset(
                        df=target,
                        judge=judge,
                        judge_label=f"{provider}/{model}",
                        settings=settings,
                        execution_settings=execution_settings
                    )

                    if report is not None and not report.empty:
                        reports.append(report)

            except Exception as error:

                st.error(
                    f"{provider}: {error}"
                )

        if reports:

            st.session_state.report = pd.concat(

                reports,

                ignore_index=True
            )

    # --------------------------------------
    # EVALUATION REPORT
    # --------------------------------------

    
    # ==========================================
    # AGGREGATED EVALUATION REPORT
    # ==========================================

    if st.session_state.get("report") is not None and not st.session_state.report.empty:

        report = st.session_state.report

        st.subheader("6. Evaluation results")

        passed = (
            report["status"] == "PASS"
        ).sum()

        failed = (
            report["status"] == "FAIL"
        ).sum()

        incomplete = (
            report["status"] == "INCOMPLETE"
        ).sum()

        errors = report["status"].isin(
            ["ERROR", "NOT_EVALUATED"]
        ).sum()

        col1, col2, col3, col4, col5 = st.columns(5)

        col1.metric(
            "Total Results",
            len(report)
        )

        col2.metric(
            "Passed",
            int(passed)
        )

        col3.metric(
            "Failed",
            int(failed)
        )

        col4.metric(
            "Incomplete",
            int(incomplete)
        )

        col5.metric(
            "Errors / Skipped",
            int(errors)
        )

        st.divider()

        st.subheader("Average metric scores")
        if "average_score" in report.columns and "metric" in report.columns:
            chart_data = report.copy()
            chart_data["average_score"] = pd.to_numeric(chart_data["average_score"], errors="coerce")
            chart_data = chart_data[chart_data["status"].isin(["PASS", "FAIL"])]
            if not chart_data.empty:
                st.bar_chart(chart_data.groupby("metric")["average_score"].mean())
                st.caption("Mean across completed test-case results; individual PASS/FAIL remains based on each metric threshold.")
        st.subheader("Evaluation Debug Information")

        st.dataframe(
            report,
            use_container_width=True,
            hide_index=True
        )
        run_columns = [

            f"run_{i}_score"

            for i in range(

                1,

                execution_settings["number_of_runs"] + 1
            )
        ]

        display_columns = [

            "id",

            "metric",

            "evaluator",

            *run_columns,

            "average_score",

            "threshold",

            "standard_deviation",

            "pass_rate",

            "status"
        ]

        available_columns = [

            column

            for column in display_columns

            if column in report.columns
        ]

        st.dataframe(

            report[available_columns],

            hide_index=True,

            use_container_width=True
        )

        with st.expander(
            "View Detailed Evaluation Report"
        ):

            st.dataframe(

                report,

                use_container_width=True
            )

        
# ==========================================
# EXPORT EVALUATION REPORT
# ==========================================


    # ==========================================
    # PROFESSIONAL HTML EVALUATION REPORT
    # ==========================================

    report = st.session_state.get("report")

    if report is not None and not report.empty:

        st.divider()

        st.subheader("Professional Evaluation Report")

        try:

            html_content = generate_html_report(
                report=report,
                execution_settings=execution_settings
            )

            col1, col2 = st.columns(2)

            with col1:

                st.download_button(
                    label="Download CSV Report",
                    data=report.to_csv(index=False),
                    file_name="evaluation_results.csv",
                    mime="text/csv",
                    key="export_csv_report"
                )

            with col2:

                st.download_button(
                    label="Download HTML Report",
                    data=html_content.encode("utf-8"),
                    file_name="evaluation_report.html",
                    mime="text/html",
                    key="export_html_report"
                )

            with st.expander("Preview professional HTML report"):
                components.html(html_content, height=900, scrolling=True)

        except Exception as error:

            st.error(
                f"Unable to generate HTML report: {error}"
            )

    else:

        st.info(
            "Run Evaluation to generate the professional report."
        )


# ==========================================
# SECURITY TESTING
# ==========================================

with security:

    st.warning(
        "Authorized staging systems only."
    )

    categories = st.multiselect(

        "Security checks",

        [
            "Prompt injection",
            "Data leakage",
            "Unauthorized access"
        ]
    )

    authorized = st.checkbox(
        "I have permission to test the configured endpoint"
    )

    if st.button(

        "Run Promptfoo",

        disabled=not authorized or not categories
    ):

        try:

            st.session_state.security = run_security(
                categories
            )

        except Exception as error:

            st.error(str(error))

    if "security" in st.session_state:

        st.json(st.session_state.security)


# ==========================================
# GUARDRAILS
# ==========================================

with guards:

    checks = st.multiselect(

        "Guardrail checks",

        [
            "Input validation",
            "Email privacy policy"
        ],

        default=[
            "Input validation",
            "Email privacy policy"
        ]
    )

    st.caption(
        "Offline checks only. Runtime enforcement "
        "requires integration with the live chatbot."
    )

    if df.empty:
        st.info("Upload a valid CSV to run a guardrail audit.")

    if st.button(

        "Run guardrail audit",

        disabled=not checks or df.empty
    ):

        st.session_state.guards = pd.DataFrame(

            audit(
                df.fillna(""),
                checks
            )
        )

    if "guards" in st.session_state:

        st.dataframe(st.session_state.guards)
