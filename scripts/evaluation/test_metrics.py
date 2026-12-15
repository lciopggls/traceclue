import unittest

from .metrics import evaluate, score


class MetricsTest(unittest.TestCase):
    def test_shifted_section(self):
        from .metrics import sections
        self.assertEqual(sections('# Payment\n## Error\n404\n## See also\nLinks'),
                         ['', 'Error', 'See also'])

    def test_partial(self):
        self.assertEqual(score(['C', 'A', 'A'], ['A', 'B']),
                         dict(hit=1, recall=.5, rr=.5, full=0))

    def test_empty(self):
        self.assertEqual(score([], ['A']), dict(hit=0, recall=0, rr=0, full=0))
        with self.assertRaises(ValueError):
            score([], [])

    def test_cutoff_and_granularity(self):
        gold = [{'doc_id': 'A', 'section': 'A#6'}]
        hits = [{'doc_id': 'A', 'section': f'A#{i}'} for i in range(1, 7)]
        results = evaluate(hits, gold)
        self.assertEqual(results['doc_id@5']['full'], 1)
        self.assertEqual(results['section@5']['hit'], 0)
        self.assertEqual(results['section@10']['rr'], 1/6)

    def test_benchmark_and_store_ids_are_independent(self):
        gold = [dict(doc_id='A', evidence_id='A#7', section='A#Error')]
        hits = [dict(doc_id='A', evidence_id='A#7', section='A#Links'),
                dict(doc_id='A', evidence_id='A#6', section='A#Error')]
        self.assertEqual(evaluate(hits, gold)['section@5']['rr'], .5)
