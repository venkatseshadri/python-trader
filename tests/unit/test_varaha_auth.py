"""
🐗 Project Varaha: Module 1 Unit Tests (Authentication)
Tests connection and session management
"""

import unittest
import os
import sys

# Add to path
sys.path.insert(0, '/home/trading_ceo/projects/python-trader')

from varaha_auth import VarahaConnect


class TestVarahaAuth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Initialize connection once for all tests"""
        print("\n" + "="*60)
        print("🐗 VARAHA AUTH - MODULE 1 TESTS")
        print("="*60)
        
        cls.engine = VarahaConnect()
        cls.connected = cls.engine.start_session()
        
        print(f"\n📡 Connection Status: {cls.connected}")

    def test_1_connection_status(self):
        """Check if session is successfully established"""
        self.assertTrue(self.connected, "Shoonya Authentication Failed")
        print(f"  ✅ Connection: {self.connected}")

    def test_2_profile_retrieval(self):
        """Check if API can fetch user profile (validates session)"""
        profile = self.engine.get_profile()
        print(f"  👤 Profile: {profile}")
        
        self.assertIsNotNone(profile)
        self.assertEqual(profile.get('stat'), 'Ok', "Failed to retrieve profile")
        print(f"  ✅ Profile OK")

    def test_3_totp_timing(self):
        """Check if TOTP generation is functional"""
        import pyotp
        
        # TOTP from config (stored in memory or environment)
        totp_seed = os.environ.get('VARAHA_TOTP', 'HQ5233H3XG5YEWZ3F47CJ43XON6755AR')
        totp = pyotp.TOTP(totp_seed).now()
        
        print(f"  🔐 TOTP Code: {totp}")
        self.assertEqual(len(totp), 6, "TOTP generation failed")
        print(f"  ✅ TOTP valid")

    def test_4_log_file_creation(self):
        """Verify that the system is logging activity for debugging"""
        log_file = 'varaha_system.log'
        
        # Check if log file exists
        exists = os.path.exists(log_file)
        print(f"  📝 Log file exists: {exists}")
        
        self.assertTrue(exists, "Logging system is not active")
        print(f"  ✅ Logging active")


if __name__ == "__main__":
    # Run tests with verbose output
    unittest.main(verbosity=2)