"""Replay a dev report without re-embedding queries. Run with python -m scripts.evaluation.analysis REPORT."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean

from .metrics import evaluate


def ranks(row, key):
    ids = [hit[key] for hit in row['hits']]
    return [ids.index(g[key]) + 1 if g[key] in ids else None for g in row['gold']]


def analyze(report):
    if report['split'] != 'dev':
        raise ValueError('Only use development data for error analysis')
    counts = Counter()
    cases = []
    for row in report['rows']:
        hits, gold = row['hits'], row['gold']
        metrics = evaluate(hits, gold)
        if metrics != row['metrics']:
            raise ValueError(f"Metric mismatch: {row['id']}")
        docs = ranks(row, 'doc_id')
        chunks = ranks(row, 'section')
        for d, c in zip(docs, chunks, strict=True):
            if c and c <= 5:
                counts['exact'] += 1
            elif d and d <= 5:
                counts['doc_only'] += 1
            else:
                counts['doc_missed'] += 1
        # Fixed top-10 pool: keep first occurrence per document, then truncate.
        unique = {}
        for hit in hits:
            unique.setdefault(hit['doc_id'], hit)
        trial = evaluate(list(unique.values()), gold)
        cases.append(dict(id=row['id'], question=row['question'], gold=gold,
                          doc_ranks=docs, chunk_ranks=chunks,
                          distinct_docs=len({h['doc_id'] for h in hits[:5]}),
                          top5=[h['evidence_id'] for h in hits[:5]],
                          original=metrics['doc_id@5']['recall'],
                          diversified=trial['doc_id@5']['recall'],
                          exact=metrics['section@5']['recall'],
                          diversified_exact=trial['section@5']['recall']))
    stats = {k: mean(c[k] for c in cases) for k in
             ('distinct_docs', 'original', 'diversified', 'exact', 'diversified_exact')}
    stats['improved'] = [c['id'] for c in cases if c['diversified'] > c['original']]
    stats['repeated'] = sum(c['distinct_docs'] < 5 for c in cases)
    stats['rank6_10'] = sum(bool(r and r > 5) for c in cases for r in c['chunk_ranks'])
    return dict(stats=stats, targets=counts, cases=cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    path = parser.parse_args().report
    result = analyze(json.loads(path.read_text(encoding='utf-8')))
    print(result['stats'], result['targets'])
    for case in result['cases']:
        print(case['id'], case['doc_ranks'], case['chunk_ranks'], case['distinct_docs'])
    path.with_suffix('.analysis.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
