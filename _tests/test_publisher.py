"""Run from the repo root using python -B -m unittest discover -s _tests."""
import copy
import json
import re
import unittest
from datetime import datetime, timezone
from pathlib import Path

from tools.pub_catalog import PRODUCTS, render, unique_keys


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.html = Path('catalog/index.html').read_text(encoding='utf-8')
        self.html = re.sub(r'updatedAt: ".*?"', 'updatedAt: "2026-12-12T13:34:00+03:30"', self.html)
        self.html = re.sub(r'validUntil: ".*?"', 'validUntil: "2026-12-19T23:59:00+03:30"', self.html)
        self.now = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)
        self.items = {k: {'v': {label: '۱۲۳٬۴۵۶' for label in labels}} for k, labels in PRODUCTS.items()}
        self.data = {'pubAt': '2026-12-12T10:04:05.967Z', 'days': 7, 'it': self.items}
        self.w = {'data': self.data}

    def test_all_prices_and_precision(self):
        out = render(self.html, self.w, self.now)
        self.assertEqual(out.count('price:123456,'), 9)
        self.assertIn('2026-12-12T13:34:05.967+03:30', out)
        self.assertIn('2026-12-19T23:59:00.000+03:30', out)
        self.assertEqual(out, render(out, self.w, self.now))
        self.items['P03']['v']['انیدروس'] = None
        with self.assertRaises(ValueError):
            render(out, self.w, self.now)
        self.data['pubAt'] = '2026-12-12T10:04:06Z'
        self.assertIn('label:"انیدروس", price:null', render(out, self.w, self.now))

    def test_no_partial_or_private_state(self):
        for mutation in (lambda w: w.update(bz={}), lambda w: w['data']['it'].pop('P07'),
                         lambda w: w['data']['it']['P06']['v'].pop('انیدروس'),
                         lambda w: w['data']['it']['P03']['v'].update(extra='2'),
                         lambda w: w['data']['it']['P01'].update(cost=2)):
            w = copy.deepcopy(self.w)
            mutation(w)
            with self.assertRaises(ValueError):
                render(self.html, w, self.now)
        with self.assertRaises(ValueError):
            json.loads('{"item":1,"item":2}', object_pairs_hook=unique_keys)

    def test_reject_invalid_or_old(self):
        for key, values in [('days', [0, True, '7', 1.5, 400]),
                            ('pubAt', ['bad', None, '2026-12-12T10:03:59Z',
                                       '2026-12-12T10:40:01','2027-02-30T00:00:00Z',
                                       '2026-12-13T10:04:06Z'])]:
            for value in values:
                with self.assertRaises(ValueError):
                    render(self.html, {'data':dict(self.data, **{key:value})}, self.now)
        with self.assertRaises(ValueError):
            render(self.html, self.w, self.now.replace(day=21))

    def test_template_drift(self):
        for part in ('id:"P03"', 'label:"انیدروس"', 'validUntil: ', ', price:'):
            with self.assertRaises(ValueError):
                render(self.html.replace(part, 'missing', 1), self.w, self.now)

    def test_metadata(self):
        self.items['P01'].update(brand='A" B', st='incoming', moq='۱۰۰۰', pack='25')
        out = render(self.html, self.w, self.now)
        self.assertIn('moqKg:1000', out)
        self.assertIn('brand:"A\\" B"', out)
        self.assertEqual(render(out, self.w, self.now), out)

    def test_bad_number(self):
        for value in ('-1', 1.1, True, 'invalid', '12,3', 10**15):
            self.items['P01']['v'][''] = value
            with self.assertRaises(ValueError):
                render(self.html, self.w, self.now)
