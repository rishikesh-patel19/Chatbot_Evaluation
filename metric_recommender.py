"""Rule-based metric recommendations, without a fixed selection count."""
import re


def recommend(question, suitable):
    q = str(question).lower().strip()
    available = set(suitable)
    def matches(pattern):
        return bool(re.search(pattern, q))

    factual = 'correctness' if 'correctness' in available else 'contextual_correctness'
    coverage = 'completeness' if 'completeness' in available else 'contextual_completeness'
    if matches(r'\b(rewrite|rephrase|simplify|make .* clearer)\b'):
        kind, reason, order = 'Clarity / rewriting', 'Assess readability and clarity of the rewritten text.', ['clarity']
    elif matches(r'\b(latest|current|today|real.time|live price)\b'):
        kind, reason, order = 'Time-sensitive / possible knowledge gap', 'Check relevance and unsupported claims; reference data may not be current.', ['relevancy', 'hallucination']
    elif matches(r'\b(valid for|is it true|surely|always|guaranteed|assume)\b'):
        kind, reason, order = 'Assumption check', 'Verify the premise and detect unsupported claims.', [factual, 'hallucination', 'faithfulness']
    elif matches(r'\b(steps|process|procedure|step.by.step|how to)\b'):
        kind, reason, order = 'Procedural explanation', 'Check factual accuracy, coverage, relevance, logical order and clarity.', [factual, coverage, 'relevancy', 'coherence', 'clarity']
    elif matches(r'\b(and|both|compare|differences|explain|describe)\b'):
        kind, reason, order = 'Multi-part / explanation', 'Check coverage of the requested topics, factual support and relevance.', [factual, coverage, 'relevancy', 'faithfulness']
    elif matches(r'\b(cover|covered|coverage|eligible|policy|insurance|refund|exclusion)\b'):
        kind, reason, order = 'Policy verification', 'Verify policy facts, conditions, exclusions and unsupported claims.', [factual, 'faithfulness', 'hallucination']
    elif matches(r'^\s*(when|how much|how many|where|which date)\b'):
        kind, reason, order = 'Direct factual lookup', 'Verify the requested fact and whether the answer directly addresses it.', [factual, 'relevancy']
    else:
        kind, reason, order = 'Factual / general question', 'Check factual support, consistency with the reference and relevance.', [factual, 'faithfulness', 'relevancy']
    picks = list(dict.fromkeys(k for k in order if k in available))
    if not picks:
        picks = [k for k in ('relevancy', 'clarity', 'coherence') if k in available]
        if picks:
            reason += ' Preferred metrics are unavailable; using compatible general response checks.'
        elif available:
            reason += ' No predefined recommendation is compatible; select an available metric manually.'
    return kind, reason, picks
