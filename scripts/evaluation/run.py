"""docker compose run --rm --no-deps -T backend python -m scripts.evaluation.run"""
import argparse
from dataclasses import replace
import asyncio
import json
import os
from collections import Counter
from datetime import datetime, timezone
from math import ceil
from pathlib import Path
from time import perf_counter

from traceclue.core.config import load_settings
from traceclue.core.execution.resources import RuntimeResources
from traceclue.core.llm.embedding.ollama import retrieval_input

from .metrics import evaluate, summary, sections, section_id

TYPES = ('simple_retrieval', 'multi_document')


class SilentSink:
    async def emit(self, *args, **kwargs):
        pass


def records(path, split):
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row['split'] == split:
                yield row


def passage_section(hit):
    heading = hit.source.locator['heading'].split(' / ', 1)[-1]
    return section_id(hit.source.doc_id, heading)


def cases(split, store, collection):
    root = Path(os.environ['TRACECLUE_DATASET_ROOT']) / 'benchmark/resolved'
    labels = {}
    for item in records(root / 'evidence_resolution.jsonl', split):
        key = item['question_id']
        if key in labels:
            raise ValueError(f'Duplicate label: {key}')
        labels[key] = item
    questions = []
    for q in records(root / 'resolved_blueprints.jsonl', split):
        kind = q['question_type']
        if kind not in TYPES:
            continue
        key = q['question_id']
        label = labels.pop(key)
        gold = label['document_evidence']
        if label['status'] != 'resolved' or not gold or not q['question'].strip():
            raise ValueError(f'Invalid case: {key}')
        for e in gold:
            chunks = store.read_document(collection, e['doc_id'])
            source = e['source_path'].removeprefix('data/')
            if not chunks or chunks[0].source.path != source:
                raise ValueError(f'Unmatched evidence: {key} {e}')
            headings = sections((root.parents[1] / 'data' / source).read_text(encoding='utf8'))
            number = int(e['evidence_id'].split('#c')[1])
            if not 1 <= number <= len(headings):
                raise ValueError(f'Invalid section: {key} {e}')
            heading = headings[number - 1]
            e['section'] = section_id(e['doc_id'], heading)
            e['chunk_ids'] = [c.id for c in chunks if heading and passage_section(c) == e['section']]
            if heading and (not e['chunk_ids'] or headings.count(heading) != 1):
                raise ValueError(f'Unmatched or ambiguous heading: {key} {e}')
            if not heading:
                print('Title-only evidence, retained as missed:', key, e['evidence_id'])
        questions.append(dict(id=key, kind=kind, question=q['question'], gold=gold))
    counts = Counter(q['kind'] for q in questions)
    if [counts[k] for k in TYPES] != ([14, 10] if split == 'dev' else [56, 40]):
        raise ValueError(f'Unexpected FlowPay v1 split: {counts}')
    return questions


async def run(split):
    settings = replace(load_settings(), retrieval_strategy='dense')
    collection = settings.knowledge_collection_id
    resources = RuntimeResources.from_settings(settings)
    try:
        retriever = resources.document_retriever(SilentSink())
        rows = cases(split, resources.vectors, collection)
        manifest = resources.vectors.get_collection(collection)['dataset_manifest_sha256']
        print(f'Validated {len(rows)} cases; warming up')
        await retriever.search(collection, retrieval_input('Webhook'), limit=10)
        for row in rows:
            text = retrieval_input(row['question'])
            start = perf_counter()
            hits = await retriever.search(collection, text, limit=10)
            row['ms'] = round((perf_counter() - start) * 1000, 3)
            row['hits'] = [dict(doc_id=h.source.doc_id, evidence_id=h.id,
                                section=passage_section(h), score=h.score) for h in hits]
            row['metrics'] = evaluate(row['hits'], row['gold'])
    finally:
        resources.close()
    groups = {'all': rows, **{t: [r for r in rows if r['kind'] == t] for t in TYPES}}
    scores = {k: summary(v) for k, v in groups.items()}
    times = sorted(row['ms'] for row in rows)
    p95 = times[ceil(.95 * len(times)) - 1]
    report = dict(strategy='dense', collection=collection, manifest=manifest, split=split,
                  model=settings.embedding.name, p95_ms=p95, summary=scores, rows=rows)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    path = Path('var/evaluation') / f'dense-{split}-{stamp}.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
    print(path, 'P95 ms:', p95)
    for group, metrics in scores.items():
        for name, values in metrics.items():
            print(group, name, {k: round(v, 4) for k, v in values.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', choices=('dev', 'test'), default='dev')
    asyncio.run(run(parser.parse_args().split))
