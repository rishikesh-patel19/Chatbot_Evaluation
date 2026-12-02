from failure_analysis import recovery
from html_report import generate_html_report
import streamlit as st
import pandas as pd


from evaluator import evaluate_dataset, normalize_context
from copy import deepcopy
import hashlib
from html import escape
from metric_recommender import recommend

METRIC_RECOMMENDATION_VERSION = "dynamic-v4"

from model_factory import (
    PROVIDERS,
    list_models,
    make_judge
)

from test_chatbot import prepare_test_dataset, generate_run_outputs
import json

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
        width="stretch"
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

    # --------------------------------------
    # GENERATE CHATBOT RESPONSES
    # --------------------------------------

    st.subheader("3. Prepare test dataset")
    if mode != "CSV dataset":

        question = (

            st.text_input("Chat with your chatbot", key="live_question", on_change=clear_report)

            if mode == "Live chatbot"

            else None
        )

        if st.button(

            "Prepare test cases",

            disabled=(
                mode == "Live chatbot"
                and not question
            )
        ):

            st.session_state.pop("report", None)

            st.session_state.pop("generated", None)

            try:

                with st.spinner(
                    "Preparing test cases..."
                ):

                    st.session_state.generated = (
                        prepare_test_dataset(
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

        st.subheader("4. Preview dataset")
        st.success(f"{len(target)} test cases ready")
        with st.expander("Preview test dataset"):
            st.dataframe(

            target,

            width="stretch"
        )

    # Each row has its own metric selection; duplicate IDs stay independent.
    st.subheader("5. Select test cases and metrics")
    selected_pairs = {}
    selected = []
    if not target.empty:
        signature = hashlib.sha256((METRIC_RECOMMENDATION_VERSION + mode + target.to_json(orient="split", default_handler=str) + str(settings)).encode()).hexdigest()[:16]
        if st.session_state.get("metric_ui_signature") != signature:
            clear_report()
            st.session_state.metric_ui_signature = signature
        rows = target.fillna("").to_dict("records")
        keys = list(settings)
        eligibility = {}
        for i, row in enumerate(rows):
            for key, config in settings.items():
                params = set(config["evaluation_params"])
                missing = []
                for field in (("question", "actual_output") if mode == "CSV dataset" else ("question",)):
                    if not str(row.get(field, "")).strip():
                        missing.append(field)
                if "EXPECTED_OUTPUT" in params and not str(row.get("expected_output", "")).strip():
                    missing.append("expected output")
                if "RETRIEVAL_CONTEXT" in params and not normalize_context(row.get("retrieval_context", "")):
                    missing.append("retrieval context")
                unsupported = params - {"INPUT", "ACTUAL_OUTPUT", "EXPECTED_OUTPUT", "RETRIEVAL_CONTEXT"}
                missing.extend(sorted(unsupported))
                eligibility[i, key] = missing

        def case_key(i):
            return f"matrix_case_{signature}_{i}"

        def metric_key(i, key):
            return f"matrix_metric_{signature}_{i}_{key}"

        recommendations = [recommend(row.get("question", ""), [k for k in keys if not eligibility[i,k]]) for i,row in enumerate(rows)]

        def defaults(i):
            return recommendations[i][2]

        def select_bulk(action):
            for i in range(len(rows)):
                st.session_state[case_key(i)] = action != "clear"
                st.session_state[metric_key(i, "selection")] = (
                    [key for key in keys if not eligibility[i, key]] if action == "all"
                    else defaults(i) if action == "smart" else []
                )
            clear_report()

        st.caption("Recommended metrics are selected automatically. Edit any case to customize its evaluation.")
        left, middle, right = st.columns(3)
        left.button("Smart selection", on_click=select_bulk, args=("smart",), width="stretch")
        middle.button("All suitable", on_click=select_bulk, args=("all",), width="stretch")
        right.button("Clear all", on_click=select_bulk, args=("clear",), width="stretch")
        for i, row in enumerate(rows):
            suitable = [key for key in keys if not eligibility[i, key]]
            case_id = str(row.get("id") or f"TC{i+1:02}")
            kind, reason, recommended = recommendations[i]
            with st.container(border=True):
                left, right = st.columns([3, 2])
                with left:
                    active = st.checkbox(f"{case_id} — {row.get('question', '')}", value=True, key=case_key(i), on_change=clear_report, disabled=not suitable)
                    st.caption(kind)
                with right:
                    selection_key = metric_key(i, "selection")
                    current = st.session_state.get(selection_key, recommended)
                    st.write(", ".join(settings[k]["name"] for k in current if k in suitable) or "No metrics selected")
                    st.caption(f"{len(current)} selected · {len(recommended)} recommended · {len(suitable)} suitable")
                with st.expander("Edit metrics / Why these metrics?"):
                    st.caption("Recommended: " + (", ".join(settings[k]["name"] for k in recommended) or "None"))
                    st.write(reason)
                    st.caption("Recommendations are heuristic, not measured rankings.")
                    chosen = st.multiselect(f"Metrics for {case_id}", options=suitable, default=recommended, format_func=lambda k: settings[k]["name"], key=selection_key, on_change=clear_report, disabled=not active or not suitable)
                    for key in keys:
                        if eligibility[i,key]:
                            st.caption(f"{settings[key]['name']} — unavailable: {', '.join(eligibility[i,key])}")
                    if not suitable:
                        st.info("Provide a question and a generated response to enable evaluation.")
                if active and chosen:
                    selected_pairs[i] = [k for k in chosen if k in suitable]
        selected = [key for key in keys if any(key in chosen for chosen in selected_pairs.values())]
    else:
        st.info("Prepare a dataset to select test cases and metrics.")

    pair_count = sum(map(len, selected_pairs.values()))
    c1, c2, c3 = st.columns(3)
    c1.metric("Cases to evaluate", len(selected_pairs))
    c2.metric("Selected case-metric pairs", pair_count)
    c3.metric("Runs per metric", execution_settings["number_of_runs"])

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

            width="stretch"
        )

    else:

        st.warning(
            "Select at least one suitable metric."
        )

    st.caption(
        "To modify metric criteria, execution steps or thresholds, "
        "use the Settings button."
    )

    # --------------------------------------
    # EXECUTE EVALUATION
    # --------------------------------------

    st.subheader("6. Run evaluation")
    st.caption("CSV mode evaluates the supplied response repeatedly." if mode == "CSV dataset" else f"Planned chatbot generations: {len(selected_pairs) * execution_settings['number_of_runs']} (shared by all judges and metrics).")
    st.caption(f"Planned metric executions: {pair_count * execution_settings['number_of_runs'] * len(providers)}")
    if st.button(

        "Run Evaluation",

        type="primary",

        disabled=(

            not selected_pairs

            or not selected

            or not providers

            or not all(str(model).strip() for model in models.values())
        )
    ):

        st.session_state.pop("report", None)

        reports = []
        evaluation_target = target.copy()
        if mode != "CSV dataset":
            evaluation_target["run_outputs"] = ""
            with st.spinner("Generating independent chatbot responses..."):
                for position in selected_pairs:
                    evaluation_target.iloc[position, evaluation_target.columns.get_loc("run_outputs")] = generate_run_outputs(
                        evaluation_target.iloc[position], execution_settings["number_of_runs"])
            for position in selected_pairs:
                row = evaluation_target.iloc[position]
                for detail in json.loads(row["run_outputs"]):
                    if not detail.get("actual_output"):
                        st.error(f"{row['id']} — Run {detail['run']}: {detail.get('generation_error') or 'No response generated'}")

        for provider, model in models.items():

            try:

                with st.spinner(

                    f"Evaluating with {provider} — {model}..."
                ):

                    judge = make_judge(
                        provider,
                        model
                    )

                    for position, chosen in selected_pairs.items():
                        run_settings = deepcopy(settings)
                        for key, config in run_settings.items():
                            config["enabled"] = key in chosen
                        report = evaluate_dataset(
                            df=evaluation_target.iloc[[position]].copy(),
                            judge=judge,
                            judge_label=f"{provider}/{model}",
                            settings=run_settings,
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

        report = st.session_state.report.drop(columns=["standard_deviation"], errors="ignore")

        st.subheader("7. Evaluation results")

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
        st.subheader("Evaluation results and failure analysis")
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


            "pass_rate",

            "status"
        ]

        available_columns = [

            column

            for column in display_columns

            if column in report.columns
        ]

        # Render actual HTML in an isolated component, not Markdown.
        # No links or navigation: FAIL is a button with a scrollable explanation.
        headers = "".join(f"<th>{escape(str(c))}</th>" for c in available_columns)
        rows = []
        for _, result in report.iterrows():
            cells = []
            for column in available_columns:
                value = result.get(column, "")
                if column == "status":
                    status = str(value).upper()
                    if status in ("FAIL", "ERROR", "NOT_EVALUATED", "INCOMPLETE"):
                        reason = str(result.get("reason", "") or "")
                        if reason.strip().lower() in ("", "nan", "none"):
                            reason = "No evaluator reasoning was recorded."
                        tip = (f"Average Score: {result.get('average_score', '—')} / Threshold: {result.get('threshold', '—')}\n\n"
                               f"Evaluator reasoning:\n{reason}\n\nRecommended action:\n{recovery(result)}")
                        cell = f'<button type="button" class="failure-trigger" data-tip="{escape(tip, quote=True)}">{escape(status)}</button>'
                    elif status == "PASS":
                        cell = '<span class="eval-pass">PASS</span>'
                    else:
                        cell = escape(str(value))
                elif pd.isna(value):
                    cell = "—"
                elif isinstance(value, float):
                    cell = f"{value:.4f}".rstrip("0").rstrip(".")
                else:
                    cell = escape(str(value))
                cells.append(f"<td>{cell}</td>")
            rows.append("<tr>" + "".join(cells) + "</tr>")
        table_html = """<!doctype html><html><head><meta charset="utf-8"><style>
        *{box-sizing:border-box} body{margin:0;font:14px system-ui,sans-serif;color:#263247;background:transparent}
        .eval-results{overflow-x:auto;border:1px solid #dce5ed;border-radius:8px}
        table{width:100%;border-collapse:collapse;font-size:13px} th,td{padding:9px 12px;border-bottom:1px solid #dce5ed;text-align:left;white-space:nowrap} th{background:#f1f4f7} tr:last-child td{border-bottom:0}
        .failure-trigger{border:0;background:none;color:#c62828;font:inherit;font-weight:600;cursor:pointer;padding:0} .eval-pass{color:#16834b;font-weight:600}
        #failure-tooltip{position:fixed;z-index:9999;width:min(420px,calc(100vw - 16px));max-height:min(420px,calc(100vh - 16px));overflow:auto;overscroll-behavior:contain;white-space:pre-wrap;overflow-wrap:anywhere;background:#10243b;color:white;padding:14px;border-radius:8px;box-shadow:0 4px 18px #0003;font-size:13px;line-height:1.5}
        @media(prefers-color-scheme:dark){body{color:#e5e7eb}th{background:#253040}.eval-pass{color:#65d69a}.failure-trigger{color:#ff8585}}
        </style></head><body>""" + '<div class="eval-results"><table><thead><tr>' + headers + '</tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div><div id="failure-tooltip" role="region" aria-label="Failure explanation" hidden></div><script>' + r"""const tip=document.getElementById('failure-tooltip');
let active=null,pinned=false,timer=null;
function cancel(){clearTimeout(timer);}
function place(){if(!active||tip.hidden)return;const r=active.getBoundingClientRect();const w=tip.offsetWidth,h=tip.offsetHeight;tip.style.left=Math.max(8,Math.min(r.right-w,innerWidth-w-8))+'px';tip.style.top=Math.max(8,Math.min(innerHeight-h-8,r.bottom+8+h<=innerHeight?r.bottom+8:r.top-h-8))+'px';}
function show(el){cancel();if(active!==el){if(active)active.setAttribute('aria-expanded','false');active=el;tip.textContent=el.dataset.tip;tip.scrollTop=0;}tip.hidden=false;el.setAttribute('aria-expanded','true');place();}
function hide(){cancel();if(active)active.setAttribute('aria-expanded','false');tip.hidden=true;active=null;pinned=false;}
function schedule(){cancel();if(!pinned)timer=setTimeout(()=>{if(!tip.matches(':hover')&&!active?.matches(':hover')&&!tip.contains(document.activeElement))hide();},350);}
document.querySelectorAll('.failure-trigger').forEach(el=>{el.setAttribute('aria-expanded','false');el.setAttribute('aria-controls','failure-tooltip');el.addEventListener('mouseenter',()=>{if(!pinned)show(el);});el.addEventListener('mouseleave',schedule);el.addEventListener('focus',()=>{if(!pinned)show(el);});el.addEventListener('blur',schedule);el.addEventListener('click',()=>{if(pinned&&active===el){hide();return;}pinned=true;show(el);});el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();el.click();}});});
tip.tabIndex=0;tip.addEventListener('mouseenter',cancel);tip.addEventListener('mouseleave',schedule);tip.addEventListener('focusin',cancel);tip.addEventListener('focusout',schedule);
document.addEventListener('pointerdown',e=>{if(!tip.contains(e.target)&&!e.target.closest('.failure-trigger'))hide();});document.addEventListener('keydown',e=>{if(e.key==='Escape')hide();});window.addEventListener('scroll',e=>{if(e.target===tip||tip.contains(e.target))return;if(pinned)place();else schedule();},true);window.addEventListener('resize',place);
""" + '</script></body></html>'
        st.iframe(table_html, height=min(650, max(200, 52 + 38 * len(rows))))

        with st.expander("Actual outputs and scores for each run"):
            for _, item in report.iterrows():
                st.markdown(f"**{item.get('id')} · {item.get('metric')} · {item.get('evaluator')}**")
                st.caption(str(item.get("question", "")))
                try:
                    details = json.loads(item.get("execution_details", "[]"))
                except (TypeError, ValueError):
                    details = []
                if not details:
                    st.warning(str(item.get("reason") or "No run details recorded."))
                for detail in details:
                    st.caption(f"Run {detail['run']} | {detail['status']} | Score: {detail['score']}")
                    st.text(detail.get("actual_output") or "No response generated")
                    st.text(str(detail.get("reason", "")))
                st.divider()
        with st.expander(
            "View Detailed Evaluation Report"
        ):

            st.dataframe(

                report,

                width="stretch"
            )

        
# ==========================================
# EXPORT EVALUATION REPORT
# ==========================================


    # ==========================================
    # PROFESSIONAL HTML EVALUATION REPORT
    # ==========================================

    report = st.session_state.get("report")
    if report is not None:
        report = report.drop(columns=["standard_deviation"], errors="ignore")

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
                st.iframe(html_content, height=900)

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
