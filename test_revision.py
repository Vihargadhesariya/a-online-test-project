"""Run python -m unittest test_revision without activation or any customer data."""
import argparse
import unittest
from k7_trial import k7_revision


class K7Revision(unittest.TestCase):
    def test_preserves_exact_token(self):
        for token in ("0" * 30 + "ab", "0123456789abcdef" * 2, "0" * 31 + "1"):
            self.assertEqual(k7_revision(token), token)

    def test_does_not_accept_demo_numbers_or_partial_tokens(self):
        for token in ("", "1", "-3", "A" * 32, "f" * 31, "a" * 33, "z" * 32, "f" * 32 + "\n"):
            with self.assertRaises(argparse.ArgumentTypeError):
                k7_revision(token)
