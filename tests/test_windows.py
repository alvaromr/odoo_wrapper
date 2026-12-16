"""Unit tests for Windows' errors and the packaged app's check, with LocalAppData in a temporary folder."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from harness import temp_state

from odoo_wrapper import windows as w


def denied():
    error = PermissionError(13, "Acceso denegado")
    error.winerror = w.ACCESS_DENIED
    return error


def write(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class WindowsCase(unittest.TestCase):
    def setUp(self):
        self.home = temp_state(self)
        self.local = os.path.join(self.home, "Local")
        os.makedirs(self.local)
        patcher = patch.dict(os.environ, {"LOCALAPPDATA": self.local})
        patcher.start()
        self.addCleanup(patcher.stop)


class PackagedTest(WindowsCase):
    def mark(self):
        return w.MARK + "f" * 32

    def test_local_app_data_comes_from_windows_or_under_the_home_folder(self):
        self.assertEqual(w.local_app_data(), self.local)
        with patch.dict(os.environ, {"LOCALAPPDATA": "", "HOME": self.home}):
            self.assertEqual(w.local_app_data(), os.path.join(self.home, "AppData", "Local"))

    def test_outside_a_packaged_app_its_mark_is_found_in_no_app_s_copy_and_removed(self):
        self.assertIsNone(w.packaged_app())
        os.makedirs(os.path.join(self.local, "Packages", "Other.App", "LocalCache", "Local"))
        self.assertIsNone(w.packaged_app())
        w.refuse_packaged()
        self.assertEqual(os.listdir(self.local), ["Packages"])

    def test_inside_one_the_mark_shows_in_its_copy_and_it_refuses_saying_what_to_do(self):
        copy = os.path.join(self.local, "Packages", "Acme.App_x", "LocalCache", "Local")
        write(os.path.join(copy, self.mark()))
        os.makedirs(os.path.join(self.local, "Packages", "A.App"))
        with patch.object(w.uuid, "uuid4", return_value=SimpleNamespace(hex="f" * 32)):
            self.assertEqual(w.packaged_app(), "Acme.App_x")
            with self.assertRaises(w.PackagedAppError) as refused:
                w.refuse_packaged()
        self.assertEqual(str(refused.exception), w.PACKAGED.format(app="Acme.App_x"))
        self.assertIsInstance(refused.exception, OSError)
        self.assertEqual(sorted(os.listdir(self.local)), ["Packages"])

    def test_access_denied_says_what_may_have_blocked_it_and_other_errors_stay_as_they_are(self):
        self.assertEqual(w.explain(denied()), f"[Errno 13] Acceso denegado. {w.DENIED}")
        self.assertEqual(w.explain(PermissionError(13, "x")), "[Errno 13] x")
        self.assertEqual(w.explain(ValueError("v")), "v")


if __name__ == "__main__":
    unittest.main()
