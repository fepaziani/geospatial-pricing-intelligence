import unittest
from decimal import Decimal as D, localcontext

from pricing import recommend


class MoneyTests(unittest.TestCase):
    def test_default_cost_vectors(self):
        for prices, cost, amounts, binds in [
            ([80, 90, 100], '72', [100, 100, 100, 100], True),
            ([80, 90, 100], '72.01', [105, 105, 105, 105], True),
            ([80, 90, 100], '72.000000000000001', [105, 105, 105, 105], True),
            ([90, 100, 110], '72', [100, 100, 100, 105], False),
            ([99, 102, 103], '72.01', [105, 105, 105, 105], False),
        ]:
            with self.subTest(prices=prices, cost=cost):
                result = recommend(prices, D(cost))
                self.assertEqual(self.strategies(result), amounts)
                self.assertIs(result['floor_binds'], binds)

    def test_one_pass_and_recomputed_quartiles(self):
        # Removing 1000 makes 50 an outlier on a second pass. Keep it.
        result = recommend([10, 10, 10, 10, 50, 1000], 1)
        self.assertEqual(result['n'], 5)
        result = recommend([90, 95, 100, 105, 110, 10000], 1)
        self.assertEqual((result['n'], result['median']), (5, D(100)))
        self.assertEqual(self.strategies(result), [5, 95, 100, 105])

    def test_result_schema_at_evidence_threshold(self):
        for n, label in [(9, 'limited'), (10, 'larger sample (not validated)')]:
            result = recommend([10] * n, 1)
            self.assertEqual(result, dict(n=n, median=D(10), floor=5, aggressive=10,
                                          balanced=10, premium=10, floor_binds=False,
                                          evidence=label))
            self.assertIs(type(result['n']), int)
            self.assertIsInstance(result['median'], D)
            self.assertIs(result['floor_binds'], False)
            self.strategies(result)

    def strategies(self, result):
        amounts = [result[k] for k in ('floor', 'aggressive', 'balanced', 'premium')]
        self.assertTrue(all(type(x) is int and x % 5 == 0 for x in amounts))
        self.assertEqual(amounts, sorted(amounts))
        return amounts

    def test_floor_boundary(self):
        for cost, floor, binds in [
            (D('71.999999999999999'), 100, False),
            (72.0, 100, False),
            (D('72.000000000000001'), 105, True),
            (72.01, 105, True),
        ]:
            result = recommend([110, 90, D(100)], cost)
            self.assertEqual(self.strategies(result), [floor, floor, floor, 105])
            self.assertIs(result['floor_binds'], binds)
        self.assertFalse(recommend([99, 102, 103], 72.01)['floor_binds'])
        self.assertTrue(recommend([80, 90, 100], 72)['floor_binds'])

    def test_repeating_floor_and_close_rates(self):
        with localcontext() as ctx:
            ctx.prec = 3
            for median, binds in [('1.38888888888888888888', True),
                                  ('1.38888888888888888889', False)]:
                result = recommend([D(median)] * 3, 1)
                self.assertIs(result['floor_binds'], binds)
                self.assertEqual(result['median'], D(median))
            self.assertEqual(recommend([1, 2, 3], 1, .9, .09)['floor'], 100)
            self.assertEqual(recommend([1, 2, 3], 1, D('.999999999999999999'), 0)['floor'], 10**18)

    def test_midpoint_and_quartiles(self):
        result = recommend([1, 2.01, D('2.02'), 3], 1, 0, 0)
        self.assertIsInstance(result['median'], D)
        self.assertEqual(result['median'], D('2.015'))
        result = recommend([1000, 10, 40, 20], 1)
        self.assertEqual(self.strategies(result), [5, 20, 30, 280])
        edge = D('100.000000000000001')
        self.assertEqual(self.strategies(recommend([100, edge, edge], 1)), [5, 105, 105, 105])

    def test_fences_and_retained_counts(self):
        middle = list(range(9, 16))
        self.assertEqual(recommend([4, *middle, 20], 1)['n'], 9)
        self.assertEqual(recommend([3.99, *middle, 20.01], 1)['n'], 7)
        for count in (3, 4, 9, 10):
            result = recommend([10] * count + ([99] if count >= 4 else []), 1)
            self.assertEqual(result['n'], count)
            self.assertEqual(result['evidence'], 'limited' if count < 10 else 'larger sample (not validated)')
        for count in range(3):
            with self.assertRaises(ValueError):
                recommend([10] * count, 1)

    def test_invalid_inputs(self):
        for bad in (True, False, None, '1', float('nan'), float('inf'), float('-inf'),
                    D('NaN'), D('sNaN'), D('Infinity'), D('-Infinity'), -1, 0):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    recommend([10, 20, 30, bad], 1)
                for field in ('cost', 'margin', 'fees'):
                    if field != 'cost' and type(bad) is int and bad == 0:
                        continue
                    args = {'cost': 1, field: bad}
                    with self.assertRaises(ValueError):
                        recommend([10, 20, 30], **args)
        for rates in [(1, 0), (0, 1), (.92, .08), (.9, .2)]:
            with self.assertRaises(ValueError):
                recommend([1, 2, 3], 1, *rates)
