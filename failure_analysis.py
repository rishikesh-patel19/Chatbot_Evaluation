import html
import pandas as pd


def recovery(row):
    metric = str(row.get('metric', '')).lower()
    if 'completeness' in metric:
        return 'List each requested part of the question. Compare the response with the reference and add any missing conditions, limits or steps. Do not invent missing facts.'
    if 'correctness' in metric:
        return 'Verify each factual claim against the trusted reference. Correct contradictory values and explicitly acknowledge information that cannot be verified.'
    if 'relevancy' in metric:
        return 'Answer the exact question first. Remove unrelated details and check that every requested topic is addressed.'
    if any(x in metric for x in ('faithfulness', 'groundedness', 'hallucination')):
        return 'Compare each claim with the supplied reference. Remove or qualify unsupported claims. Check retrieval quality and instruct the chatbot to acknowledge missing information.'
    if 'clarity' in metric or 'coherence' in metric:
        return 'Rewrite the response in a clear logical order, remove ambiguity and contradictions, and preserve verified facts.'
    return 'Review the judge reasoning against the configured evaluation steps, correct the identified issue, and rerun this metric.'


def failure_table(report):
    def e(value):
        return html.escape(str(value), quote=True)
    rows, details = [], []
    for i, (_, row) in enumerate(report.iterrows()):
        status = str(row.get('status', ''))
        link = f'<button type="button" class="failure-link" onclick="var d=document.getElementById(\'failure-{i}\'); d.open=true; d.scrollIntoView({{block:\'start\'}});">View failure analysis</button>' if status == 'FAIL' else '—'
        cells = ''.join(f'<td>{e(row.get(k, "—"))}</td>' for k in ('id','metric','evaluator','average_score','threshold','status'))
        rows.append(f'<tr>{cells}<td>{link}</td></tr>')
        if status == 'FAIL':
            fields = [('Question',row.get('question','')),('Actual response',row.get('actual_output','')),('Expected answer',row.get('expected_output','')),('Judge reasoning',row.get('reason','')),('Recommended corrective action (rule-based)',recovery(row))]
            body = ''.join(f'<h4>{e(k)}</h4><p>{e(v)}</p>' for k,v in fields if str(v).strip() not in ('','None','nan'))
            details.append(f'<details id="failure-{i}"><summary>{e(row.get("id",""))} · {e(row.get("metric",""))} · {e(row.get("evaluator",""))}</summary>{body}<p>After correcting the chatbot or reference, regenerate the response and rerun this case and metric.</p></details>')
    return '''<style>.failure-table{overflow:auto}.failure-table table{border-collapse:collapse;width:100%;font:inherit}.failure-table th,.failure-table td{padding:10px;border-bottom:1px solid #b8c2ce;text-align:left}.failure-table .failure-link{color:#1675b9;background:none;border:0;padding:0;text-decoration:underline;cursor:pointer;font:inherit}.failure-table details{padding:12px;border-bottom:1px solid #b8c2ce;scroll-margin-top:12px}.failure-table p{white-space:pre-wrap;overflow-wrap:anywhere}.failure-table summary{cursor:pointer}</style><div class="failure-table"><table><thead><tr><th>Test case</th><th>Metric</th><th>Evaluator</th><th>Average score</th><th>Threshold</th><th>Status</th><th>Analysis</th></tr></thead><tbody>''' + ''.join(rows) + '</tbody></table>' + ''.join(details) + '</div>'
