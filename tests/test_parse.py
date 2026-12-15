"""Offline unit tests for xread input parsing (no network)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import xread


class TestParseRef(unittest.TestCase):
    def test_full_url(self):
        self.assertEqual(
            xread.parse_ref("https://x.com/dotey/status/2132572492434682273"),
            ("dotey", "2132572492434682273"),
        )
    
    def test_twitter_domain_and_mobile(self):
        self.assertEqual(
            xread.parse_ref("https://mobile.twitter.com/a/status/1234567890123"),
            ("a", "1234567890123"),
        )
    
    def test_bare_id(self):
        self.assertEqual(xread.parse_ref("2132631888401703410"), (None, "2132631888401703410"))
    
    def test_bad_input(self):
        self.assertEqual(xread.parse_ref("not a url"), (None, None))
        
        
if __name__ == "__main__":
    unittest.main()
