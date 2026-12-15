import unittest

from traceclue.core.knowledge.contracts import Passage, PassageSource
from traceclue.core.knowledge.hybrid import BM25, fuse, select_hits, tokens


def chunk(doc, n, text):
    source = PassageSource('demo', doc, n, '', '', {}, {})
    return Passage(f'{doc}:{n}', doc, text, 0., source)


class HybridTest(unittest.TestCase):
    a = chunk('A', 1, 'FP-4041')
    b = chunk('A', 2, 'payment_id')
    c = chunk('B', 1, 'Webhook')

    def test_terms(self):
        self.assertEqual(list(tokens('支付成功 FP-4041 Payment_ID')),
                         ['支付', '付成', '成功', 'fp-4041', 'payment_id'])

    def test_index(self):
        index = BM25([self.a, self.b, self.c])
        self.assertEqual(index.search('fp-4041', 1)[0].id, self.a.id)
        self.assertEqual(index.search('FP-4042', 1), [])

    def test_fusion(self):
        result = fuse([self.a, self.b], [self.c, self.b, self.c])
        self.assertEqual([p.id for p in result], ['A:2', 'A:1', 'B:1'])
        self.assertAlmostEqual(result[0].score, 2 / 62)
        self.assertEqual(self.b.score, 0.)

    def test_cap(self):
        hits = [self.a, self.b, self.c]
        self.assertEqual(select_hits(hits, 2, 1), [self.a, self.c])
        self.assertEqual(select_hits(hits, 2, None), hits[:2])
