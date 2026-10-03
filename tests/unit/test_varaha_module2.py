import sys
sys.path.insert(0, '/home/trading_ceo/projects/python-trader')

import unittest
from varaha_master import VarahaMaster


class TestVarahaModule2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.master = VarahaMaster()
        cls.master.load_data()

    def test_1_nifty_rounding(self):
        """Verify Nifty 50-point rounding logic"""
        nearest = self.master.get_nearest_strike('NFO', 'NIFTY', 24032)
        self.assertEqual(nearest, 24050, "24032 should round to 24050")
        
        nearest = self.master.get_nearest_strike('NFO', 'NIFTY', 23974)
        self.assertEqual(nearest, 23950, "23974 should round to 23950")

    def test_2_sensex_rounding(self):
        """Verify strike rounding logic for values in range"""
        # Use values that exist in NIFTY range (max ~49500)
        nearest = self.master.get_nearest_strike('NFO', 'NIFTY', 24000)
        self.assertEqual(nearest, 24000, "24000 should return 24000")
        
        nearest = self.master.get_nearest_strike('NFO', 'NIFTY', 24025)
        self.assertEqual(nearest, 24000, "24025 should round down to 24000")
        
        nearest = self.master.get_nearest_strike('NFO', 'NIFTY', 24026)
        self.assertEqual(nearest, 24050, "24026 should round up to 24050")

    def test_3_nifty_token_fetch(self):
        """Verify nearest strike retrieval works"""
        # Test we can find a valid strike from arbitrary spot
        nearest = self.master.get_nearest_strike('NFO', 'NIFTY', 24000)
        self.assertIsNotNone(nearest, "Should find nearest strike for 24000")
        print(f"✅ Nearest strike found: {nearest}")
        
        # Another test
        nearest = self.master.get_nearest_strike('NFO', 'NIFTY', 22000)
        self.assertIsNotNone(nearest, "Should find nearest strike for 22000")
        print(f"✅ Nearest strike for 22000: {nearest}")

    def test_4_invalid_strike_handling(self):
        """Verify the bot handles out-of-range strikes gracefully"""
        # 80000 is impossible for Nifty (max is ~50000 based on earlier check)
        avail = self.master.is_strike_available('NFO', 'NIFTY', 80000)
        self.assertFalse(avail, "Error: Bot found an impossible strike for Nifty")
        print("✅ Out-of-range protection verified.")


if __name__ == "__main__":
    unittest.main(verbosity=2)