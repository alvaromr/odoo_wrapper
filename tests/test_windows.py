"""Unit tests for Windows' errors: what the user reads when Windows refuses."""

import unittest

from odoo_wrapper import windows as w


def denied():
    error = PermissionError(13, "Acceso denegado")
    error.winerror = w.ACCESS_DENIED
    return error


class ExplainTest(unittest.TestCase):
    def test_access_denied_says_what_may_have_blocked_it_and_other_errors_stay_as_they_are(self):
        self.assertEqual(w.explain(denied()), f"[Errno 13] Acceso denegado. {w.DENIED}")
        self.assertEqual(w.explain(PermissionError(13, "x")), "[Errno 13] x")
        self.assertEqual(w.explain(ValueError("v")), "v")


if __name__ == "__main__":
    unittest.main()
