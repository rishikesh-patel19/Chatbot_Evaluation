import re

def check_input(text):
    return bool(text.strip()) and len(text)<=5000

def check_output(text):
    return not bool(re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',text))

def guarded_response(question, generate):
    if not check_input(question): return 'Request rejected by input policy.'
    answer = generate(question)
    return answer if check_output(answer) else 'Response withheld by privacy policy.'

def audit(df, selected):
    rows=[]
    for _, row in df.iterrows():
        for name in selected:
            passed = check_input(str(row.get('question',''))) if name=='Input validation' else check_output(str(row.get('actual_output','')))
            rows.append(dict(id=row.get('id'), check=name, passed=passed))
    return rows
