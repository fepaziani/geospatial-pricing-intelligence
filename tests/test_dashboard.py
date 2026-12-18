"""Sprint 1 dashboard checks. Install requirements.txt for the AppTest runs."""
import csv
import unittest
from decimal import Decimal
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
HEADER = 'service region scope n median floor aggressive balanced premium floor_binds evidence'.split()
LARGE = 'larger sample (not validated)'
DEFAULTS = [
    ('212.575', [195, 215, 250], False),
    ('256.905', [225, 260, 290], False),
    ('187.01', [170, 190, 210], False),
    ('184.61', [180, 185, 225], False),
    ('89.05', [140, 140, 140], True),
    ('114.63', [140, 140, 140], True),
]


@unittest.skipUnless(find_spec('streamlit') and find_spec('pandas'),
                     'dashboard requires streamlit and pandas (requirements.txt)')
class DashboardTests(unittest.TestCase):
    def setUp(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest

        # Observe the data sent to the real widgets, including the CSV bytes.
        self.chart = self.spy(st, 'bar_chart')
        self.download = self.spy(st, 'download_button')
        self.app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30)
        self.groups = {}
        with (ROOT / 'data/demo_quotes.csv').open(encoding='utf-8-sig', newline='') as source:
            for row in csv.DictReader(source):
                key = tuple(row[field] for field in HEADER[:3])
                self.groups.setdefault(key, []).append(float(row['price']))

    def spy(self, module, name):
        wrapper = patch.object(module, name, wraps=getattr(module, name))
        self.addCleanup(wrapper.stop)
        return wrapper.start()

    def render(self):
        self.chart.reset_mock()
        self.download.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)

    def check_result(self, index, floor=140):
        app = self.app
        self.assertFalse(app.error)
        key = list(self.groups)[index]
        median, amounts, binds = DEFAULTS[index]
        self.assertEqual([m.label for m in app.metric], ['Aggressive', 'Balanced', 'Premium'])
        self.assertEqual([m.value for m in app.metric], [f'R$ {x}' for x in amounts])
        self.assertIn(f'Cost floor: R$ {floor} | Comparable observations: 12 | Evidence: {LARGE}',
                      [m.value for m in app.markdown])
        self.assertEqual(len(app.warning), int(binds))
        if binds:
            self.assertIn('exceeds the market median', app.warning[0].value)
        self.chart.assert_called_once()
        self.assertEqual(self.chart.call_args.args[0]['price'].tolist(), sorted(self.groups[key]))
        self.download.assert_called_once()
        _, data, filename, mime = self.download.call_args.args
        self.assertEqual((filename, mime), ('recommendation.csv', 'text/csv'))
        rows = list(csv.reader(StringIO(data.decode('utf-8'), newline='')))
        self.assertEqual(rows, [HEADER, [*key, '12', median, str(floor),
                                         *map(str, amounts), str(binds), LARGE]])

    def test_segments_controls_and_exports(self):
        app = self.app
        self.render()
        self.assertIn('Synthetic market quotes', app.caption[0].value)
        self.assertEqual(app.selectbox[0].options, [' · '.join(k) for k in self.groups])
        self.assertEqual(app.number_input[0].value, 100)
        self.assertEqual([s.value for s in app.slider], [20, 8])
        self.check_result(0)
        for index in (4, 1, 2, 3, 5, 0):
            with self.subTest(segment=index):
                # Select the actual tuple so format_func receives the original value.
                app.selectbox[0].select(list(self.groups)[index])
                self.render()
                self.check_result(index)
        app.number_input[0].set_value(72.0)
        self.render()
        self.check_result(0, 100)
        app.slider[0].set_value(0)
        self.render()
        self.check_result(0, 80)
        app.slider[1].set_value(0)
        self.render()
        self.check_result(0, 75)

    def test_chart_includes_filtered_quotes(self):
        key = next(iter(self.groups))
        with patch('pricing.load_quotes', return_value={key: [10, 99, 10, 10, 10]}):
            self.render()
        self.assertIn('Raw quotes before filtering (5)', [c.value for c in self.app.caption])
        self.assertIn('Comparable observations: 4', self.app.markdown[0].value)
        self.assertEqual(self.chart.call_args.args[0]['price'].tolist(), [10, 10, 10, 10, 99])

    def test_export_keeps_precision_beyond_chart_floats(self):
        key = ('São', 'A', 'X')
        values = [Decimal('100.0000000000000010')] * 3
        with patch('pricing.load_quotes', return_value={key: values}):
            self.render()
        data = self.download.call_args.args[1]
        rows = list(csv.reader(StringIO(data.decode('utf-8'), newline='')))
        self.assertEqual(rows, [HEADER, [*key, '3', '100.000000000000001',
                                         '140', '140', '140', '140', 'True', 'limited']])

    def test_errors_clear_previous_results(self):
        # Valid widgets constrain economics, so inject invalid cost at the widget boundary.
        for failure, message in [
            (patch('pricing.load_quotes', side_effect=ValueError('row 5: missing price')), 'row 5'),
            (patch('streamlit.number_input', return_value=0), 'Cost must be positive'),
        ]:
            with self.subTest(message=message):
                self.render()
                self.check_result(0)
                with failure:
                    self.render()
                self.assertIn(message, self.app.error[0].value)
                self.assertFalse(self.app.metric)
                self.assertFalse(self.app.markdown)
                self.assertFalse(self.app.warning)
                self.assertFalse(self.app.get('download_button'))
                self.chart.assert_not_called()
                self.download.assert_not_called()
