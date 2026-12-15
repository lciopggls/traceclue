from statistics import mean
import re


def sections(text):
    """FlowPay counts the title-only preamble; the index skips it."""
    if text.startswith('---'):
        text = text.split('---', 2)[2]
    return [s.splitlines()[0][3:].strip() if s.startswith('## ') else ''
            for s in re.split(r'(?m)(?=^## )', text) if s.strip()]


def section_id(doc_id, heading):
    return f'{doc_id}#{heading}'


def score(ranked, gold):
    expected = set(gold)
    if not expected:
        raise ValueError('Missing evidence')
    matched = expected.intersection(ranked)
    rr = next((1 / i for i, item in enumerate(ranked, 1) if item in expected), 0)
    return dict(hit=int(bool(matched)), recall=len(matched) / len(expected),
                rr=rr, full=int(matched == expected))


def evaluate(hits, evidence):
    result = {}
    for k in (5, 10):
        # Keep the original chunk ranks, including repeated documents.
        for key in ('doc_id', 'section'):
            scores = score([h[key] for h in hits[:k]], [e[key] for e in evidence])
            result[f'{key}@{k}'] = scores
    return result


def summary(rows):
    return {key: {name: mean(r['metrics'][key][name] for r in rows) for name in scores}
            for key, scores in rows[0]['metrics'].items()}
