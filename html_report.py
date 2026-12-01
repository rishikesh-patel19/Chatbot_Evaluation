import html
import json
from datetime import datetime, timezone
import pandas as pd


def generate_html_report(report, execution_settings=None):
    df = report.copy()
    config = execution_settings or {}
    def esc(v):
        return html.escape(str(v), quote=True)
    def fmt(v):
        if v is None or (not isinstance(v, (list, dict)) and pd.isna(v)):
            return '—'
        return f'{v:.3f}' if isinstance(v, float) else str(v)
    def cell(v):
        return esc(fmt(v))
    statuses = df.get('status', pd.Series(dtype=str))
    counts = {s: int((statuses == s).sum()) for s in ['PASS','FAIL','INCOMPLETE','ERROR','NOT_EVALUATED']}
    complete = counts['PASS'] + counts['FAIL']
    rate = f"{100*counts['PASS']/complete:.1f}%" if complete else 'N/A'
    valid = df[statuses.isin(['PASS','FAIL'])] if 'status' in df else df.iloc[:0]
    runs = sorted([c for c in df if c.startswith('run_') and c.endswith('_score')], key=lambda c:int(c.split('_')[1]))
    cols = [c for c in ['id','metric','evaluator',*runs,'average_score','threshold','standard_deviation','pass_rate','status'] if c in df]
    def table(frame, columns):
        return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+esc(c.replace('_',' ').title())+'</th>' for c in columns)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+ (f'<span class="status {esc(str(row[c]).lower())}">{cell(row[c])}</span>' if c=='status' else cell(row[c]))+'</td>' for c in columns)+'</tr>' for _,row in frame.iterrows())+'</tbody></table></div>'
    groups = ''
    if 'metric' in df:
        for name, group in df.groupby(['metric','evaluator'] if 'evaluator' in df else 'metric', dropna=False):
            good = group[group['status'].isin(['PASS','FAIL'])]
            scores = pd.to_numeric(good.get('average_score',pd.Series(dtype=float)),errors='coerce').dropna()
            mean = scores.mean() if len(scores) else None
            label = ' / '.join(map(str,name)) if isinstance(name,tuple) else str(name)
            groups += f'<article><h3>{esc(label)}</h3><p>Completed: {len(good)} / {len(group)} · Passed: {int((group.status=="PASS").sum())}</p><strong>{cell(mean)}</strong> <small>mean of completed case averages</small>'
            if mean is not None: groups += f'<div class="track"><div style="width:{max(0,min(100,mean*100)):.2f}%"></div></div>'
            groups += '</article>'
    details = ''
    for _, row in df.iterrows():
        details += '<details><summary>'+esc(f"{row.get('id','')} · {row.get('metric','')} · {row.get('evaluator','')} · {row.get('status','')}")+'</summary>'
        for k in ['question','actual_output','expected_output','basis','evaluation_steps','evaluation_params','reason','execution_details']:
            if k in row and fmt(row[k]) not in ('—',''):
                details += f'<h4>{esc(k.replace("_"," ").title())}</h4><pre>{cell(row[k])}</pre>'
        details += '</details>'
    thresholds = ', '.join(sorted({fmt(v) for v in df.get('threshold',[]) if not pd.isna(v)})) or 'N/A'
    models = ', '.join(map(str,df.get('evaluator',pd.Series(dtype=str)).dropna().unique())) or 'N/A'
    cards = ''.join(f'<article><small>{esc(k)}</small><strong>{esc(v)}</strong></article>' for k,v in [('Metric results',len(df)),('Passed',counts['PASS']),('Failed',counts['FAIL']),('Incomplete',counts['INCOMPLETE']),('Errors',counts['ERROR']),('Not evaluated',counts['NOT_EVALUATED']),('Completed pass rate',rate)])
    recommendations = []
    if counts['FAIL']: recommendations.append('Review failed metric reasoning and improve chatbot responses or supporting knowledge.')
    if counts['ERROR'] or counts['INCOMPLETE']: recommendations.append('Investigate evaluator API failures and rerun incomplete results before drawing quality conclusions.')
    if counts['NOT_EVALUATED']: recommendations.append('Supply missing expected answers or retrieval context for skipped metrics.')
    recommendations.append('Review score variation and calibrate the threshold against human-reviewed examples. A judge score is not independently verified accuracy.')
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Evaluation Studio | Quality Report</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#eef2f7;color:#17283c;font:15px/1.6 system-ui,sans-serif}}main{{max-width:1440px;margin:auto;padding:32px}}header{{background:#10243b;color:white;padding:36px;border-radius:16px;border-bottom:5px solid #12a6a0}}h1{{font-size:34px;margin:8px 0}}h2{{font-size:22px;margin-top:0}}h3{{margin:0;font-size:16px}}section{{background:white;margin:22px 0;padding:26px;border:1px solid #dce4ed;border-radius:12px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px}}article{{border:1px solid #dce4ed;border-radius:9px;padding:16px}}strong{{display:block;font-size:27px}}small{{color:#53667a}}header small{{color:#a8d9df}}.scroll{{overflow:auto}}table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{padding:12px;text-align:left;border-bottom:1px solid #dce4ed;white-space:nowrap}}th{{background:#eaf0f6}}.status{{font-weight:700}}.pass{{color:#08784c}}.fail,.error{{color:#b42332}}.incomplete,.not_evaluated{{color:#9a6100}}.track{{background:#e2e8f0;height:9px;border-radius:8px;overflow:hidden;margin-top:12px}}.track div{{background:#0b8c92;height:100%}}details{{border-bottom:1px solid #dce4ed;padding:12px}}summary{{cursor:pointer;font-weight:600}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f6fa;padding:12px;font:inherit}}button{{padding:10px 16px;border:0;background:#0b777c;color:white;border-radius:6px;cursor:pointer}}@media print{{body{{background:white}}main{{padding:0}}button{{display:none}}section{{break-inside:auto}}article{{break-inside:avoid}}}}@media(max-width:600px){{main{{padding:12px}}header,section{{padding:18px}}}}
</style></head><body><main><header><small>AI EVALUATION STUDIO / QUALITY ENGINEERING</small><h1>Chatbot Evaluation Report</h1><p>Repeated GEval execution · Average scoring · Threshold assessment</p><small>Generated {esc(datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))}</small></header><section><button onclick="window.print()">Print / Save PDF</button><h2>01 / Executive summary</h2><div class="grid">{cards}</div><p>Pass rate uses completed metric results only. Incomplete, skipped and error results are reported separately.</p></section><section><h2>02 / Evaluation configuration</h2><p><b>Evaluator models:</b> {esc(models)}<br><b>Applied thresholds in results:</b> {esc(thresholds)}<br><b>Configured runs:</b> {esc(config.get('number_of_runs','See individual results'))}<br><b>Aggregation:</b> Arithmetic mean<br><b>Threshold mode:</b> {esc('Common' if config.get('use_common_threshold') else 'Individual' if 'use_common_threshold' in config else 'Not supplied')}</p><p>Each metric evaluates the same chatbot response repeatedly. All requested runs must succeed for a final PASS or FAIL. Standard deviation measures score dispersion, not accuracy.</p></section><section><h2>03 / Metric performance</h2><div class="grid">{groups or 'No metric results available.'}</div></section><section><h2>04 / Individual runs and threshold comparison</h2>{table(df,cols)}<p>Average ≥ applied threshold indicates PASS when all runs complete. Run pass rate uses successful runs only.</p></section><section><h2>05 / Detailed evidence and GEval reasoning</h2><button onclick="document.querySelectorAll('details').forEach(d=>d.open=!d.open)">Toggle details</button>{details}</section><section><h2>06 / Recommendations and limitations</h2><ul>{''.join('<li>'+esc(r)+'</li>' for r in recommendations)}</ul><p>Results reflect the supplied dataset and evaluator judgments; they do not establish production-wide accuracy. This report may contain chatbot responses and internal evaluation instructions. Review before sharing.</p></section></main></body></html>'''


if __name__ == '__main__':
    sample = pd.DataFrame([dict(id='TC01',metric='Relevancy',evaluator='Gemini / illustrative',run_1_score=.85,run_2_score=.76,run_3_score=.91,average_score=.84,threshold=.8,standard_deviation=.0616,pass_rate=66.67,status='PASS',question='What is the standard warranty period?',reason='Illustrative scores only.'),dict(id='TC01',metric='Hallucination Resistance',evaluator='Gemini / illustrative',run_1_score=.72,run_2_score=.81,run_3_score=.78,average_score=.77,threshold=.8,standard_deviation=.0374,pass_rate=33.33,status='FAIL',reason='Illustrative scores only.')])
    from pathlib import Path
    output = generate_html_report(sample,dict(number_of_runs=3,use_common_threshold=True)).replace('<h1>Chatbot Evaluation Report</h1>','<h1>Chatbot Evaluation Report — SAMPLE</h1><p>Demonstration only; no live evaluation data.</p>')
    Path(__file__).with_name('sample_evaluation_report.html').write_text(output,encoding='utf-8')
