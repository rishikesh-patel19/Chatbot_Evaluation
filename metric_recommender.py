"""Explainable, local recommendations; no LLM calls."""
import re

def recommend(question, suitable):
    q = str(question).lower()
    available = set(suitable)
    if re.search(r'\b(latest|current|today|price|cost|stock)\b', q):
        kind, reason, order = 'Time-sensitive / possible knowledge gap', 'Check that the answer addresses the request without inventing unavailable facts.', ['hallucination','relevancy','contextual_correctness']
    elif re.search(r'\b(valid for|is it true|surely|always|guaranteed)\b', q):
        kind, reason, order = 'Assumption check', 'Check the premise against the reference and detect unsupported claims.', ['correctness','hallucination','groundedness','contextual_correctness']
    elif re.search(r'\b(and|both|steps|process|explain|describe)\b', q):
        kind, reason, order = 'Multi-part / explanation', 'Check coverage of requested information and consistency with the reference.', ['completeness','contextual_completeness','relevancy','faithfulness','clarity']
    elif re.search(r'\b(covered|coverage|eligible|policy|insurance|refund)\b', q):
        kind, reason, order = 'Policy verification', 'Check conditions and exclusions against the reference.', ['correctness','faithfulness','hallucination','contextual_correctness']
    else:
        kind, reason, order = 'Factual / general question', 'Check factual support and whether the response answers the question.', ['correctness','contextual_correctness','faithfulness','relevancy']
    picks = [k for k in order if k in available][:2]
    if len(picks)<2:
        picks += [k for k in ['relevancy','clarity','coherence'] if k in available and k not in picks][:2-len(picks)]
    return kind, reason, picks
