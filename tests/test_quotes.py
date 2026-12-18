import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from pricing import load_quotes


HEADER = 'service,region,scope,provider,price\n'


class QuoteTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'quotes.csv'

    def load(self, content):
        self.path.write_bytes(content.encode('utf-8') if isinstance(content, str) else content)
        return load_quotes(self.path)

    def test_reordered_columns_precision_and_provider_reuse(self):
        groups = self.load(
            '\ufeffprice,provider,scope,region,service,note\n'
            ' 100.000000000000001 , Acme ," X, Y ", A , S ,\n'
            '1,ACME,"X, Y",A,s,\n'
            '2,ACME,"X, Y",B,S,\n'
            '3,ACME,Z,A,S,\n'
            '4,b,"X, Y",A,S,\n'
            '4,c,"X, Y",A,S,\n'
        )
        self.assertEqual(list(groups), [('S', 'A', 'X, Y'), ('s', 'A', 'X, Y'),
                                        ('S', 'B', 'X, Y'), ('S', 'A', 'Z')])
        self.assertEqual(groups['S', 'A', 'X, Y'], [Decimal('100.000000000000001'), 4, 4])
        for prices in groups.values():
            for price in prices:
                self.assertIsInstance(price, Decimal)

    def test_duplicate_across_trimmed_rows(self):
        with self.assertRaisesRegex(ValueError, "row 3.*duplicate provider.*STRASSE.*segment.*S.*A.*X"):
            self.load(HEADER + ' S ,A,X, Straße ,1\nS, A , X ,STRASSE,99999\n')

    def test_headers_and_empty_files(self):
        for content, error in [
            ('', 'header'), (HEADER, 'No quote'),
            (HEADER.replace('region,', ''), 'header.*region'),
            (HEADER.strip() + ', price ', 'header.*duplicate.*price'),
            ('"service,region', 'header.*CSV'),
        ]:
            with self.subTest(content=content), self.assertRaisesRegex(ValueError, error):
                self.load(content)

    def test_blank_required_cells(self):
        for index, name in enumerate(HEADER.strip().split(',')):
            cells = ['S', 'A', 'X', 'p', '1']
            cells[index] = '  '
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, f'row 2.*{name}'):
                self.load(HEADER + ','.join(cells))

    def test_invalid_prices(self):
        for price in ('0', '-1', 'NaN', 'sNaN', 'Infinity', '-inf', 'abc', '1_2'):
            with self.subTest(price=price), self.assertRaisesRegex(ValueError, 'row 2.*price'):
                self.load(HEADER + 'S,A,X,p,' + price)

    def test_malformed_late_record_rejects_entire_file(self):
        prefix = (HEADER + 'S,A,X,p,1\nS,A,X,q,2\nS,A,X,r,3\n').encode()
        for tail in (b'\n', b'S,B,X,p', b'S,B,X,p,4,extra', b'S,B,"X,p,4',
                     b'S,B,"X"oops,p,4', b'S,B,X,\xff,4', b'S,B,X,p,bad'):
            with self.subTest(tail=tail), self.assertRaisesRegex(ValueError, 'row 5'):
                self.load(prefix + tail)

    def test_demo_groups(self):
        groups = load_quotes('data/demo_quotes.csv')
        self.assertEqual([len(values) for values in groups.values()], [12] * 6)
        self.assertEqual(next(iter(groups.values()))[0], Decimal('246.03'))
