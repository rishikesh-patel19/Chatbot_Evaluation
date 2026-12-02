from failure_analysis import recovery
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
    cols = [c for c in ['id','metric','evaluator',*runs,'average_score','threshold','pass_rate','status'] if c in df]
    def status_cell(row):
        status = str(row.get('status', ''))
        label = f'<span class="status {esc(status.lower())}">{esc(status)}</span>'
        if status != 'FAIL':
            return label
        reason = fmt(row.get('reason'))
        if reason in ('—', ''):
            reason = 'No evaluator reasoning was recorded.'
        tooltip = (f"Score: {fmt(row.get('average_score'))} / Threshold: {fmt(row.get('threshold'))}\n\n"
                   f"Evaluator reasoning: {reason}\n\nSuggested action: {recovery(row)}")
        return f'<span class="failure-trigger" tabindex="0" role="button" aria-label="{esc(tooltip)}" data-tip="{esc(tooltip)}">{label}</span>'
    def table(frame, columns):
        return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+esc(c.replace('_',' ').title())+'</th>' for c in columns)+'</tr></thead><tbody>'+''.join('<tr data-status="'+esc(row.get('status',''))+'">'+''.join('<td>'+ (status_cell(row) if c=='status' else cell(row[c]))+'</td>' for c in columns)+'</tr>' for _,row in frame.iterrows())+'</tbody></table></div>'
    details = ''
    for _, row in df.iterrows():
        details += '<details><summary>'+esc(f"{row.get('id','')} · {row.get('metric','')} · {row.get('evaluator','')} · {row.get('status','')}")+'</summary>'
        for k in ['question','actual_output','expected_output','basis','evaluation_steps','evaluation_params','reason','execution_details']:
            if k in row and fmt(row[k]) not in ('—',''):
                details += f'<h4>{esc(k.replace("_"," ").title())}</h4><pre>{cell(row[k])}</pre>'
        details += '</details>'
    thresholds = ', '.join(sorted({fmt(v) for v in df.get('threshold',[]) if not pd.isna(v)})) or 'N/A'
    models = ', '.join(map(str,df.get('evaluator',pd.Series(dtype=str)).dropna().unique())) or 'N/A'
    unique_cases = df['id'].replace('', pd.NA).nunique() if 'id' in df else None
    items = [('Test Cases', unique_cases if unique_cases is not None else 'N/A'),
             ('Test Cases Metric Result',len(df)),('Test Cases Passed',counts['PASS']),
             ('Test Cases Failed',counts['FAIL']),('Completed pass rate',rate)]
    for status, label in [('INCOMPLETE','Test Cases Incomplete'),('ERROR','Test Cases Errors'),('NOT_EVALUATED','Test Cases Not Evaluated')]:
        if counts[status]:
            items.append((label,counts[status]))
    cards = ''.join(f'<article><small>{esc(k)}</small><strong>{esc(v)}</strong></article>' for k,v in items)
    # Only completed metric results contribute to the quality profile.
    profile = []
    if {'metric','average_score'}.issubset(valid.columns):
        scores = valid.copy()
        scores['average_score'] = pd.to_numeric(scores['average_score'], errors='coerce')
        scores = scores[scores['average_score'].between(0,1)]
        for metric, group in scores.groupby('metric'):
            score = group['average_score'].mean()
            failed = int(group['status'].eq('FAIL').sum())
            profile.append((str(metric),float(score),failed,len(group)))
    profile.sort(key=lambda x: (-x[1],x[0]))
    bars = ''.join(f'<div class="quality-row"><div>{esc(m)} <small>· {n} completed · {f} failed</small></div><div class="bar"><div style="width:{v*100:.2f}%"></div></div><b>{v*100:.1f}%</b></div>' for m,v,f,n in profile) or '<p>No completed scores available.</p>'
    findings = []
    if profile:
        m,v,f,n = profile[0]
        findings.append(('Highest average score',f'{m}: {v:.3f} across {n} completed results.'))
        if len(profile)>1:
            m,v,f,n = profile[-1]
            findings.append(('Lowest average score',f'{m}: {v:.3f} across {n} completed results.'))
    failures = df[statuses.eq('FAIL')] if 'status' in df else df.iloc[:0]
    if not failures.empty:
        worst = failures.assign(_gap=pd.to_numeric(failures.get('threshold',pd.Series(index=failures.index,dtype=float)),errors='coerce')-pd.to_numeric(failures.get('average_score',pd.Series(index=failures.index,dtype=float)),errors='coerce')).sort_values('_gap',ascending=False).iloc[0]
        findings.append(('Recommended action',f"{worst.get('metric','')}: {recovery(worst)}"))
    elif complete:
        findings.append(('Recommended action','No completed results failed. Review any unfinished results and expand coverage before release.'))
    else:
        findings.append(('Recommended action','Complete evaluation runs before interpreting quality.'))
    insights = ''.join(f'<div class="finding"><b>{esc(k)}</b><p>{esc(v)}</p></div>' for k,v in findings)
    assessment = 'Needs attention' if counts['FAIL'] else ('Evaluation incomplete' if len(df)==0 or complete<len(df) else 'All completed results passed')
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Evaluation Studio | Quality Report</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#eef2f7;color:#17283c;font:15px/1.6 system-ui,sans-serif}}main{{max-width:1440px;margin:auto;padding:32px}}header{{background:#10243b;color:white;padding:36px;border-radius:16px;border-bottom:5px solid #12a6a0}}h1{{font-size:34px;margin:8px 0}}h2{{font-size:22px;margin-top:0}}h3{{margin:0;font-size:16px}}section{{background:white;margin:22px 0;padding:26px;border:1px solid #dce4ed;border-radius:12px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px}}article{{border:1px solid #dce4ed;border-radius:9px;padding:16px}}strong{{display:block;font-size:27px}}small{{color:#53667a}}header small{{color:#a8d9df}}.scroll{{overflow:auto}}table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{padding:12px;text-align:left;border-bottom:1px solid #dce4ed;white-space:nowrap}}th{{background:#eaf0f6}}.status{{font-weight:700}}.pass{{color:#08784c}}.fail,.error{{color:#b42332}}.incomplete,.not_evaluated{{color:#9a6100}}.track{{background:#e2e8f0;height:9px;border-radius:8px;overflow:hidden;margin-top:12px}}.track div{{background:#0b8c92;height:100%}}details{{border-bottom:1px solid #dce4ed;padding:12px}}summary{{cursor:pointer;font-weight:600}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f6fa;padding:12px;font:inherit}}button{{padding:10px 16px;border:0;background:#0b777c;color:white;border-radius:6px;cursor:pointer}}@media print{{body{{background:white}}main{{padding:0}}button{{display:none}}section{{break-inside:auto}}article{{break-inside:avoid}}}}@media(max-width:600px){{main{{padding:12px}}header,section{{padding:18px}}}}
.failure-trigger{{cursor:pointer;text-decoration:underline dotted;text-underline-offset:3px}}#failure-tooltip{{position:fixed;z-index:9999;width:min(420px,calc(100vw - 24px));max-height:min(420px,65vh);overflow:auto;overscroll-behavior:contain;white-space:pre-wrap;overflow-wrap:anywhere;background:#10243b;color:white;padding:14px;border-radius:8px;box-shadow:0 4px 18px #0003;font-size:13px;line-height:1.5}}
.quality-row{{display:grid;grid-template-columns:minmax(180px,1fr) 2fr 65px;gap:14px;align-items:center;margin:12px 0}}.bar{{height:10px;background:#e2e8f0;border-radius:8px;overflow:hidden}}.bar div{{height:100%;background:#0b8c92}}.finding{{border-left:3px solid #0b8c92;padding:4px 14px;margin:12px 0}}.finding p{{margin:4px 0}}.filters{{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}}.filters button[aria-pressed="true"]{{background:#10243b}}.meta{{display:flex;gap:16px;flex-wrap:wrap}}@media(max-width:600px){{.quality-row{{grid-template-columns:1fr 65px}}.quality-row>div:first-child{{grid-column:1/-1}}}}@media print{{#failure-tooltip{{display:none!important}}}}
</style></head><body><main><header><small>AI EVALUATION STUDIO / QUALITY ENGINEERING</small><h1>Chatbot Evaluation Report</h1><p>Repeated GEval execution · Average scoring · Threshold assessment</p><small>Generated {esc(datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))}</small></header><section><button onclick="window.print()">Print / Save PDF</button><h2>01 / Executive summary</h2><p><b>{esc(assessment)}</b></p><div class="grid">{cards}</div><small>Passed and failed counts refer to case–metric–evaluator results, not unique cases. Pass rate excludes unfinished results.</small></section><section><h2>02 / Quality overview</h2>{bars}<small>Mean scores across completed results, pooled across evaluators. Scores are not pass rates.</small></section><section><h2>03 / Evaluation results</h2><div class="filters"><button data-filter="ALL" aria-pressed="true">All results</button><button data-filter="PASS" aria-pressed="false">Passed</button><button data-filter="FAIL" aria-pressed="false">Failed</button><button data-filter="OTHER" aria-pressed="false">Other</button></div>{table(df,cols)}<small>Hover or click FAIL to see evaluator reasoning and suggested action.</small><details><summary>Detailed evidence and execution reasoning</summary>{details}</details></section><section><h2>04 / Evaluation information</h2><div class="meta"><span><b>Evaluator:</b> {esc(models)}</span><span><b>Framework:</b> DeepEval GEval</span><span><b>Thresholds:</b> {esc(thresholds)}</span><span><b>Configured runs:</b> {esc(config.get('number_of_runs','See results'))}</span><span><b>Aggregation:</b> Mean</span></div><p><small>Scores represent LLM-based judgments, not independently verified accuracy or production readiness.</small></p></section></main><div id="failure-tooltip" role="region" aria-label="Failure explanation" hidden></div><script>
document.querySelectorAll('[data-filter]').forEach(b=>b.addEventListener('click',()=>{{hide();document.querySelectorAll('[data-filter]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));document.querySelectorAll('tr[data-status]').forEach(r=>{{const f=b.dataset.filter,s=r.dataset.status;r.hidden=!(f==='ALL'||f===s||(f==='OTHER'&&!['PASS','FAIL'].includes(s)));}});}}));
const tip=document.getElementById('failure-tooltip');
let active=null,pinned=false,timer=null;
function cancel(){{clearTimeout(timer);}}
function place(){{if(!active||tip.hidden)return;const r=active.getBoundingClientRect();const w=tip.offsetWidth,h=tip.offsetHeight;tip.style.left=Math.max(8,Math.min(r.right-w,innerWidth-w-8))+'px';tip.style.top=Math.max(8,Math.min(innerHeight-h-8,r.bottom+8+h<=innerHeight?r.bottom+8:r.top-h-8))+'px';}}
function show(el){{cancel();if(active!==el){{if(active)active.setAttribute('aria-expanded','false');active=el;tip.textContent=el.dataset.tip;tip.scrollTop=0;}}tip.hidden=false;el.setAttribute('aria-expanded','true');place();}}
function hide(){{cancel();if(active)active.setAttribute('aria-expanded','false');tip.hidden=true;active=null;pinned=false;}}
function schedule(){{cancel();if(!pinned)timer=setTimeout(()=>{{if(!tip.matches(':hover')&&!active?.matches(':hover')&&!tip.contains(document.activeElement))hide();}},350);}}
document.querySelectorAll('.failure-trigger').forEach(el=>{{el.setAttribute('aria-expanded','false');el.setAttribute('aria-controls','failure-tooltip');el.addEventListener('mouseenter',()=>{{if(!pinned)show(el);}});el.addEventListener('mouseleave',schedule);el.addEventListener('focus',()=>{{if(!pinned)show(el);}});el.addEventListener('blur',schedule);el.addEventListener('click',()=>{{if(pinned&&active===el){{hide();return;}}pinned=true;show(el);}});el.addEventListener('keydown',e=>{{if(e.key==='Enter'||e.key===' '){{e.preventDefault();el.click();}}}});}});
tip.tabIndex=0;tip.addEventListener('mouseenter',cancel);tip.addEventListener('mouseleave',schedule);tip.addEventListener('focusin',cancel);tip.addEventListener('focusout',schedule);
document.addEventListener('pointerdown',e=>{{if(!tip.contains(e.target)&&!e.target.closest('.failure-trigger'))hide();}});document.addEventListener('keydown',e=>{{if(e.key==='Escape')hide();}});window.addEventListener('scroll',e=>{{if(e.target===tip||tip.contains(e.target))return;if(pinned)place();else schedule();}},true);window.addEventListener('resize',place);
</script></body></html>'''


if __name__ == '__main__':
    sample = pd.DataFrame([dict(id='TC01',metric='Relevancy',evaluator='Gemini / illustrative',run_1_score=.85,run_2_score=.76,run_3_score=.91,average_score=.84,threshold=.8,pass_rate=66.67,status='PASS',question='What is the standard warranty period?',reason='Illustrative scores only.'),dict(id='TC01',metric='Hallucination Resistance',evaluator='Gemini / illustrative',run_1_score=.72,run_2_score=.81,run_3_score=.78,average_score=.77,threshold=.8,pass_rate=33.33,status='FAIL',reason='Illustrative scores only.')])
    from pathlib import Path
    output = generate_html_report(sample,dict(number_of_runs=3,use_common_threshold=True)).replace('<h1>Chatbot Evaluation Report</h1>','<h1>Chatbot Evaluation Report — SAMPLE</h1><p>Demonstration only; no live evaluation data.</p>')
    Path(__file__).with_name('sample_evaluation_report.html').write_text(output,encoding='utf-8')
