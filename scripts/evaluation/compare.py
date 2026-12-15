"""Compare retrieval strategies on development questions only."""
import asyncio
from dataclasses import replace
import json
from datetime import datetime, timezone
from pathlib import Path

from traceclue.core.config import load_settings
from traceclue.core.execution.resources import RuntimeResources
from traceclue.core.knowledge.hybrid import BM25, fuse, select_hits
from traceclue.core.llm.embedding.ollama import retrieval_input

from .metrics import evaluate, summary
from .run import SilentSink, cases, passage_section

DEPTH = 30
K = 60


def corpus(store, collection):
    with store.pool.connection() as db:
        docs = db.execute('SELECT doc_id FROM documents WHERE collection_id=%s ORDER BY doc_id',
                          (collection,)).fetchall()
    for doc in docs:
        yield from store.read_document(collection, doc['doc_id'])


async def main():
    settings = replace(load_settings(), retrieval_strategy='dense')
    collection = settings.knowledge_collection_id
    resources = RuntimeResources.from_settings(settings)
    results = {}
    try:
        store = resources.vectors
        questions = cases('dev', store, collection)
        manifest = store.get_collection(collection)['dataset_manifest_sha256']
        dense = resources.document_retriever(SilentSink())
        index = BM25(corpus(store, collection))
        print('Indexed chunks:', len(index.items))
        for row in questions:
            query = row['question']
            vectors = await dense.search(collection, retrieval_input(query), limit=DEPTH)
            sparse = index.search(query, DEPTH)
            channels = {'dense': vectors, 'bm25': sparse, 'rrf': fuse(vectors, sparse, k=K)}
            for name, ranked in channels.items():
                for cap in (None, 1, 2, 3):
                    label = name if cap is None else f'{name}-cap{cap}'
                    hits = [dict(doc_id=h.source.doc_id, evidence_id=h.id,
                                 section=passage_section(h), score=h.score)
                            for h in select_hits(ranked, 10, cap)]
                    results.setdefault(label, []).append(dict(
                        id=row['id'], hits=hits, metrics=evaluate(hits, row['gold'])))
    finally:
        resources.close()
    summaries = {name: summary(rows) for name, rows in results.items()}
    report = dict(split='dev', collection=collection, manifest=manifest, depth=DEPTH,
                  rrf_k=K, model=settings.embedding.name, questions=questions,
                  summary=summaries, results=results)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    path = Path('var/evaluation') / f'compare-dev-{stamp}.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf8') as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
    print(path, 'Recall: doc@5 section@5 doc@10 section@10')
    for name, scores in summaries.items():
        print(name, *(round(v['recall'], 4) for v in scores.values()))


if __name__ == '__main__':
    asyncio.run(main())
