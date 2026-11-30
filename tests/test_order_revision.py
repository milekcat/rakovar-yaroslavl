import unittest
from order_revision import revise_items, RevisionError

class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.item = dict(id="crab", unit="кг", quantity=1, quantity_milli=1000,
                         unit_price=2499, line_total=2499, reserved_milli=1000)

    def test_increase(self):
        result = revise_items([self.item], {"crab": 1250})
        self.assertEqual(result["subtotal_rub"], 3124)
        self.assertEqual(result["stock_delta_milli"], {"crab": 250})
        self.assertEqual(self.item["quantity_milli"], 1000)

    def test_decrease(self):
        self.assertEqual(revise_items([self.item], {"crab": 750})["stock_delta_milli"], {"crab": -250})

    def test_gift_preserved(self):
        gift = dict(self.item, gift=True, unit_price=0, line_total=0)
        self.assertEqual(revise_items([self.item, gift], {"crab": 1200})["items"][1], gift)

    def test_invalid(self):
        for value in (True, 0, -1, 50001, 1.5, "1000"):
            with self.subTest(value=value), self.assertRaises(RevisionError):
                revise_items([self.item], {"crab": value})
        with self.assertRaises(RevisionError):
            revise_items([dict(self.item, unit="шт")], {"crab": 1200})
        with self.assertRaises(RevisionError):
            revise_items([self.item], {"other": 1200})

    def test_untracked(self):
        self.assertEqual(revise_items([dict(self.item, reserved_milli=0)], {"crab": 1200})["stock_delta_milli"], {})
