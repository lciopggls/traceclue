"""Fixed FlowPay holdout. Run: python -m scripts.evaluation.holdout"""
import asyncio
from dataclasses import replace
import json
from datetime import datetime, timezone
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter

from traceclue.core.config import load_settings
from traceclue.core.execution.resources import RuntimeResources
from traceclue.core.knowledge.hybrid import BM25, fuse, select_hits
from traceclue.core.llm.embedding.ollama import retrieval_input

from .compare import corpus
from .metrics import evaluate, summary
from .run import TYPES, SilentSink, cases, passage_section

CAPS = {'dense': None, 'bm25-cap2': 2, 'rrf-cap3': 3}
DEPTH, K, LIMIT = 30, 60, 10


async def main():
    settings = replace(load_settings(), retrieval_strategy='dense')
    collection = settings.knowledge_collection_id
    resources = RuntimeResources.from_settings(settings)
    results = {name: [] for name in CAPS}
    try:
        store = resources.vectors
        questions = cases('test', store, collection)
        manifest = store.get_collection(collection)['dataset_manifest_sha256']
        dense = resources.document_retriever(SilentSink())
        start = perf_counter()
        index = BM25(corpus(store, collection), k1=1.5, b=.75)
        build_ms = (perf_counter() - start) * 1000

        async def retrieve(name, query):
            if name == 'dense':
                return await dense.search(collection, retrieval_input(query), limit=LIMIT)
            ranked = index.search(query, DEPTH)
            if name == 'rrf-cap3':
                vectors = await dense.search(collection, retrieval_input(query), limit=DEPTH)
                ranked = fuse(vectors, ranked, k=K)
            return select_hits(ranked, LIMIT, CAPS[name])

        names = list(CAPS)
        for name in names:
            await retrieve(name, 'Webhook')
        for i, q in enumerate(questions):
            offset = i % len(names)
            for name in names[offset:] + names[:offset]:
                start = perf_counter()
                passages = await retrieve(name, q['question'])
                ms = (perf_counter() - start) * 1000
                hits = [dict(doc_id=p.source.doc_id, evidence_id=p.id,
                             section=passage_section(p), score=p.score) for p in passages]
                results[name].append(dict(id=q['id'], kind=q['kind'], ms=ms,
                                          hits=hits, metrics=evaluate(hits, q['gold'])))
            if (i + 1) % 24 == 0:
                print(f'{i + 1}/{len(questions)}', flush=True)
    finally:
        resources.close()

    stats = {}
    for name, rows in results.items():
        times = sorted(r['ms'] for r in rows)
        stats[name] = dict(p50_ms=median(times), p95_ms=times[ceil(.95 * len(times)) - 1],
                           all=summary(rows), by_type={t: summary([r for r in rows if r['kind'] == t])
                                                       for t in TYPES})
        print(name, stats[name]['all'], 'p95', stats[name]['p95_ms'])
    report = dict(split='test', collection=collection, manifest=manifest, model=settings.embedding.name,
                  depth=DEPTH, limit=LIMIT, caps=CAPS, rrf_k=K, k1=1.5, b=.75,
                  chunks=len(index.items), build_ms=build_ms, questions=questions,
                  summary=stats, results=results)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    path = Path('var/evaluation') / f'holdout-{stamp}.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf8') as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
    print(path)


if __name__ == '__main__':
    asyncio.run(main())
