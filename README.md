# AI Evaluation Studio
Extended from the supplied project. Original metric factories and dataset retained; original CLI and dashboard are archived as legacy scripts. No credentials, virtual environment or old result files included.

## Windows setup (PowerShell)
```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
Set GOOGLE_API_KEY in .env. Run `python -m streamlit run app.py` from this folder. Existing Gemini model setting is retained; change config.py if your account does not support it.

Quality: select metrics and thresholds; only selected metrics execute. Hallucination is a custom GEval reference-support metric (higher is better), not the version-dependent built-in HallucinationMetric. Faithfulness requires a retrieval_context CSV column. Expected output must be a trusted reference. API errors are NOT_EVALUATED, not failures. Quality CSV checkpoints are saved in results/quality.csv.

Security: install Node.js and `npm install -g promptfoo`. Set CHATBOT_URL and optional CHATBOT_TOKEN in .env. Adapter expects POST {"question":"..."} and JSON {"answer":"..."}; adapt security/provider.js to your API. Seed synthetic canaries in an authorized isolated staging environment. Basic negative assertions only; a pass does not prove security. For broader automated red teaming use `promptfoo redteam init` and configure the authorized target and supported plugins. Do not use real customer data.

Guardrails: basic input length and email policy checks, not comprehensive security. Offline audits do not protect the live chatbot. Integrate guardrails.engine.guarded_response in the actual chatbot service; enforce authentication, authorization and tool permissions separately.

Validation: syntax and local guardrail smoke checks only; live Gemini, Streamlit and Promptfoo integration require your environment and were not executed. Original dependency pin retained from source.
