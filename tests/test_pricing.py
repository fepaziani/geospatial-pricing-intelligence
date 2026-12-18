import unittest
from pricing import recommend, load_quotes

class PricingTests(unittest.TestCase):
    def test_floor_and_order(self):
        r=recommend([80,90,100,110,120],100)
        self.assertGreaterEqual(r['aggressive'],100/.72)
        self.assertLessEqual(r['aggressive'],r['balanced'])
        self.assertLessEqual(r['balanced'],r['premium'])
        self.assertTrue(r['floor_binds'])
    def test_outlier(self):
        self.assertEqual(recommend([90,95,100,105,110,10000],30)['n'],5)
    def test_small_sample(self):
        with self.assertRaises(ValueError): recommend([1,2],1)
    def test_bad_margin(self):
        with self.assertRaises(ValueError): recommend([1,2,3],1,.9,.2)
    def test_demo(self):
        self.assertEqual(len(load_quotes('data/demo_quotes.csv')),6)
