import unittest

from sp_ms.catalog import audit, populated


class CatalogTest(unittest.TestCase):
    def test_empty_vs_known(self):
        self.assertTrue(all(populated(x) for x in (False, 0, [0], 'NONE')))
        self.assertFalse(any(populated(x) for x in (None, '', [], {})))

    def test_pinned_tables(self):
        tables = audit()['tables']
        self.assertEqual(tables['chess']['records'], 310)
        self.assertEqual(tables['chess']['loadout_slots'], 24)
        self.assertEqual(tables['chess']['populated']['canHitFly'], 310)
        self.assertEqual(tables['items']['populated']['params'], 111)
        self.assertEqual(tables['bosses']['records'], 16)
