import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GOOD = 'service,region,scope,provider,price\nS,A,X,p1,80\nS,A,X,p2,90\nS,A,X,p3,100\n'


class BatchTests(unittest.TestCase):
    def cli(self, *args, quotes=None):
        with tempfile.TemporaryDirectory() as directory:
            if quotes is not None:
                path = Path(directory) / 'quotes.csv'
                path.write_text(quotes, encoding='utf-8')
                args += ('--quotes', str(path))
            return subprocess.run([sys.executable, 'pricing.py', *args], cwd=ROOT,
                                  capture_output=True, timeout=15)

    def failure(self, result):
        self.assertEqual(result.stdout, b'')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(b'error:', result.stderr)
        self.assertNotIn(b'Traceback', result.stderr)
        return result.stderr.lower()

    def records(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b'')
        self.assertTrue(result.stdout.endswith(b'\n'))
        return [json.loads(line, parse_float=Decimal)
                for line in result.stdout.decode('utf-8').splitlines()]

    def test_late_short_segment(self):
        quotes = GOOD + 'S,B,X,p1,80\nS,B,X,p2,90\n'
        error = self.failure(self.cli('--cost', '72', quotes=quotes))
        self.assertIn(b"('s', 'b', 'x')", error)
        self.assertRegex(error, rb'three|3')
        rows = self.records(self.cli('--cost', '72', quotes=quotes + 'S,B,X,p3,100\n'))
        self.assertEqual([(r['segment'][1], r['floor']) for r in rows], [('A', 100), ('B', 100)])

    def test_malformed_final_row(self):
        error = self.failure(self.cli('--cost', '72', quotes=GOOD + 'S,B,X,p1\n'))
        self.assertIn(b'row 5', error)

    def test_missing_inputs_and_duplicate(self):
        self.assertIn(b'--cost', self.failure(self.cli()).split(b'error:')[-1])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'absent.csv'
            error = self.failure(self.cli('--cost', '72', '--quotes', str(path)))
            self.assertIn(b'absent.csv', error)
        error = self.failure(self.cli('--cost', '72', quotes=GOOD + 'S,A,X, P1 ,99999\n'))
        for part in (b'row 5', b'duplicate', b'p1', b"('s', 'a', 'x')"):
            self.assertIn(part, error)

    def test_plain_decimal_json(self):
        for prices, median in [
            (['100.000000000000001'] * 3, '100.000000000000001'),
            (['1', '2.01', '2.02', '3'], '2.015'),
            (['1e-8'] * 3, '0.00000001'),
            (['100.00'] * 3, '100'),
        ]:
            with self.subTest(prices=prices):
                quotes = GOOD.splitlines()[0] + '\n' + ''.join(
                    f'"S ""test""",A,X,p{i},{price}\n' for i, price in enumerate(prices))
                result = self.cli('--cost', '1', quotes=quotes)
                row, = self.records(result)
                self.assertEqual(row['segment'], ['S "test"', 'A', 'X'])
                self.assertEqual(row['median'], Decimal(median))
                self.assertIs(type(row['floor_binds']), bool)
                tokens = json.loads(result.stdout, parse_float=str, parse_int=str)
                self.assertEqual(tokens['median'], median)

    def test_invalid_rates(self):
        for margin, fees in [('0.92', '0.08'), ('-0.01', '0'), ('0', 'NaN'), ('bad', '0')]:
            with self.subTest(margin=margin, fees=fees):
                error = self.failure(self.cli('--cost', '72', '--margin', margin, '--fees', fees))
                self.assertRegex(error, rb'margin|fees')

    def test_underscored_decimals(self):
        for option, value in [('--cost', '1_000'), ('--margin', '0.2_0'), ('--fees', '0.0_8')]:
            with self.subTest(option=option):
                args = [] if option == '--cost' else ['--cost', '72']
                error = self.failure(self.cli(*args, option, value, quotes=GOOD))
                self.assertIn(option.encode(), error.split(b'error:')[-1])

    def test_global_option_diagnostics(self):
        for option, value in [('--cost', 'NaN'), ('--cost', '0'), ('--margin', 'NaN'),
                              ('--fees', '-0.01'), ('--margin', '0.92')]:
            with self.subTest(option=option, value=value):
                args = [] if option == '--cost' else ['--cost', '72']
                error = self.failure(self.cli(*args, option, value, quotes=GOOD))
                diagnostic = error.split(b'error:')[-1]
                self.assertIn(option.encode(), diagnostic)
                self.assertNotIn(b'segment', diagnostic)

    def test_exact_numbers_and_unicode(self):
        quotes = GOOD.replace('S,A', 'São,A').replace(',90\n', ',100.0000000000000010\n').replace(',100\n', ',110\n')
        result = self.cli('--cost', '72.000000000000001', quotes=quotes)
        row, = self.records(result)
        self.assertIn('São'.encode(), result.stdout)
        self.assertEqual(row['median'], Decimal('100.000000000000001'))
        self.assertRegex(result.stdout, rb'100\.000000000000001,')
        self.assertEqual(row['floor'], 105)

    def test_demo(self):
        rows = self.records(self.cli('--cost', '100'))
        self.assertEqual(rows, self.records(self.cli('--cost', '100', '--margin', '.20', '--fees', '.08')))
        expected = [
            ('Refrigerator repair', 'Labor only, minor repair', '212.575', 195, 215, 250),
            ('Refrigerator repair', 'Labor only, minor repair', '256.905', 225, 260, 290),
            ('Sofa cleaning', 'Three-seat sofa', '187.01', 170, 190, 210),
            ('Sofa cleaning', 'Three-seat sofa', '184.61', 180, 185, 225),
            ('Shower repair', 'Heating element replacement, labor only', '89.05', 140, 140, 140),
            ('Shower repair', 'Heating element replacement, labor only', '114.63', 140, 140, 140),
        ]
        self.assertEqual(len(rows), 6)
        for i, (service, scope, median, low, mid, high) in enumerate(expected):
            self.assertEqual(rows[i], dict(
                segment=[service, 'Region B' if i % 2 else 'Region A', scope],
                n=12, median=Decimal(median), floor=140, aggressive=low,
                balanced=mid, premium=high, floor_binds=i >= 4,
                evidence='larger sample (not validated)'))
