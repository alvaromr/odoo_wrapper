"""Unit tests for the Windows bundle and Windows' errors: folders and launchers on disk, the registry mocked."""

import io
import os
import runpy
import sys
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call, patch

from harness import logged, temp_state

from odoo_wrapper import windows as w


def denied():
    error = PermissionError(13, "Acceso denegado")
    error.winerror = w.ACCESS_DENIED
    return error


def write(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def bundle(folder, version="1.2.3"):
    write(os.path.join(folder, "python.exe"), "exe")
    write(os.path.join(folder, "odoo_wrapper", "__init__.py"), f'"""Doc."""\n\n__version__ = "{version}"\n')
    write(os.path.join(folder, "odoo_wrapper", "__pycache__", "x.pyc"), "cache")
    return folder


def contents(folder):
    return sorted(
        os.path.relpath(os.path.join(path, name), folder) for path, _, names in os.walk(folder) for name in names
    )


class WindowsCase(unittest.TestCase):
    def setUp(self):
        self.home = temp_state(self)
        self.local = os.path.join(self.home, "Local")
        os.makedirs(self.local)
        patcher = patch.dict(os.environ, {"LOCALAPPDATA": self.local})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.root = os.path.join(self.local, *w.PROGRAMS)


class PackagedTest(WindowsCase):
    def mark(self):
        return w.MARK + "f" * 32

    def test_local_app_data_comes_from_windows_or_under_the_home_folder(self):
        self.assertEqual(w.local_app_data(), self.local)
        self.assertEqual(w.install_root(), self.root)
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

    def test_the_mark_is_written_in_local_app_data_and_looked_for_by_each_app_s_exact_path(self):
        packages = os.path.join(self.local, "Packages")
        os.makedirs(packages)
        copy = os.path.join(packages, "A.App", "LocalCache", "Local", self.mark())
        with (
            patch.object(w.uuid, "uuid4", return_value=SimpleNamespace(hex="f" * 32)),
            patch.object(w.os, "listdir", side_effect=lambda path: ["A.App"] if path == packages else []),
            patch.object(w.os.path, "exists", side_effect=lambda path: path == copy),
            patch.object(w.os, "remove", wraps=os.remove) as remove,
        ):
            self.assertEqual(w.packaged_app(), "A.App")
        remove.assert_called_once_with(os.path.join(self.local, self.mark()))

    def test_access_denied_says_what_may_have_blocked_it_and_other_errors_stay_as_they_are(self):
        self.assertEqual(w.explain(denied()), f"[Errno 13] Acceso denegado. {w.DENIED}")
        self.assertEqual(w.explain(PermissionError(13, "x")), "[Errno 13] x")
        self.assertEqual(w.explain(ValueError("v")), "v")


class BundleTest(WindowsCase):
    def test_a_bundle_is_the_package_beside_the_interpreter_on_windows(self):
        here = os.path.dirname(w.process.HERE)
        with patch.object(sys, "executable", os.path.join(here, "python.exe")):
            with patch.object(sys, "platform", "win32"):
                self.assertEqual(w.bundle_folder(), here)
            with patch.object(sys, "platform", "darwin"):
                self.assertIsNone(w.bundle_folder())
        with patch.object(sys, "platform", "win32"):
            self.assertIsNone(w.bundle_folder())

    def test_a_copy_goes_to_its_version_s_folder_without_caches_and_one_there_is_kept(self):
        source = bundle(os.path.join(self.home, "tmp"))
        folder = w.copy_in(source, self.root)
        self.assertEqual(folder, os.path.join(self.root, "1.2.3"))
        self.assertEqual(contents(folder), ["odoo_wrapper/__init__.py", "python.exe"])
        write(os.path.join(source, "python.exe"), "other")
        self.assertEqual(w.copy_in(source, self.root), folder)
        with open(os.path.join(folder, "python.exe")) as f:
            self.assertEqual(f.read(), "exe")
        self.assertEqual(os.listdir(self.root), ["1.2.3"])

    def test_a_folder_that_names_no_version_is_refused_and_its_copy_removed(self):
        source = bundle(os.path.join(self.home, "tmp"))
        write(os.path.join(source, "odoo_wrapper", "__init__.py"), "nothing")
        with self.assertRaisesRegex(ValueError, "no dice su versión"):
            w.copy_in(source, self.root)
        self.assertEqual(os.listdir(self.root), [])

    def test_a_zip_is_unpacked_to_its_version_s_folder_and_a_broken_one_leaves_nothing(self):
        archive = os.path.join(self.home, "b.zip")
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("python.exe", "exe")
            z.writestr("odoo_wrapper/__init__.py", '__version__ = "2.0.0"\n')
        folder = w.unpack(archive, self.root)
        self.assertEqual(folder, os.path.join(self.root, "2.0.0"))
        self.assertEqual(contents(folder), ["odoo_wrapper/__init__.py", "python.exe"])
        write(archive, "not a zip")
        with self.assertRaises(zipfile.BadZipFile):
            w.unpack(archive, self.root)
        self.assertEqual(os.listdir(self.root), ["2.0.0"])

    def test_a_version_is_read_from_the_package_s_exact_file_as_utf_8(self):
        folder = bundle(os.path.join(self.home, "tmp"))
        with patch.object(w, "open", create=True, wraps=open) as opened:
            self.assertEqual(w.version_of(folder), "1.2.3")
        opened.assert_called_once_with(os.path.join(folder, "odoo_wrapper", "__init__.py"), encoding="utf-8")

    def test_a_bundle_is_staged_under_its_root(self):
        self.assertEqual(os.path.dirname(w.staging(self.root)), self.root)

    def test_the_launchers_name_the_version_beside_them_and_keep_cmd_from_reading_on(self):
        w.write_launchers(self.root, os.path.join(self.root, "1.0.0"))
        with patch.object(w, "open", create=True, wraps=open) as opened:
            w.write_launchers(self.root, os.path.join(self.root, "1.2.3"))
        self.assertEqual(
            opened.call_args_list,
            [
                call(os.path.join(self.root, "bin", f"{name}.cmd"), "w", encoding="ascii", newline="\r\n")
                for name in ("odoo", "odoo-dashboard")
            ],
        )
        for name, module in (("odoo", "odoo_wrapper.cli"), ("odoo-dashboard", "odoo_wrapper.dashboard")):
            with open(os.path.join(self.root, "bin", f"{name}.cmd"), "rb") as f:
                self.assertEqual(
                    f.read(),
                    f'@"%~dp0..\\1.2.3\\python.exe" -m {module} %* & call exit /b %%errorlevel%%\r\n'.encode(),
                )

    def test_older_versions_are_pruned_and_one_that_cannot_go_is_logged(self):
        for name in ("1.0.0", "1.1.0", "1.2.0", "bin", ".staging-x"):
            os.makedirs(os.path.join(self.root, name))
        real = w.shutil.rmtree

        def rmtree(path):
            if path.endswith("1.0.0"):
                raise denied()
            real(path)

        with logged() as out, patch.object(w.shutil, "rmtree", side_effect=rmtree):
            w.prune(self.root, [os.path.join(self.root, "1.2.0"), "/elsewhere/1.1.0"])
        self.assertEqual(sorted(os.listdir(self.root)), [".staging-x", "1.0.0", "1.1.0", "1.2.0", "bin"])
        self.assertEqual(
            out.getvalue(),
            f"WARNING No se pudo borrar la versión anterior 1.0.0: [Errno 13] Acceso denegado. {w.DENIED}\n",
        )
        w.prune(self.root, ["1.2.0"])
        self.assertEqual(sorted(os.listdir(self.root)), [".staging-x", "1.2.0", "bin"])


class PathTest(WindowsCase):
    def setUp(self):
        super().setUp()
        self.winreg = SimpleNamespace(
            HKEY_CURRENT_USER="HKCU",
            KEY_QUERY_VALUE=1,
            KEY_SET_VALUE=2,
            REG_SZ=1,
            REG_EXPAND_SZ=2,
            OpenKey=MagicMock(),
            QueryValueEx=Mock(),
            SetValueEx=Mock(),
        )
        self.ctypes = SimpleNamespace(windll=SimpleNamespace(user32=Mock()))
        modules = {"winreg": self.winreg, "ctypes": self.ctypes}
        patcher = patch.object(w.importlib, "import_module", side_effect=modules.__getitem__)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.key = self.winreg.OpenKey.return_value.__enter__.return_value

    def broadcasts(self):
        return self.ctypes.windll.user32.SendMessageTimeoutW.call_args_list

    def test_a_folder_is_appended_to_the_user_s_path_keeping_its_kind_and_programs_are_told(self):
        self.winreg.QueryValueEx.return_value = ("C:\\a;;C:\\b;", 1)
        self.assertTrue(w.add_to_path("C:\\odoo\\bin"))
        self.winreg.OpenKey.assert_called_once_with("HKCU", "Environment", 0, 3)
        self.winreg.QueryValueEx.assert_called_once_with(self.key, "Path")
        self.winreg.SetValueEx.assert_called_once_with(self.key, "Path", 0, 1, "C:\\a;C:\\b;C:\\odoo\\bin")
        self.assertEqual(
            [c.args for c in self.broadcasts()],
            [(0xFFFF, 0x001A, 0, "Environment", 2, w.BROADCAST_TIMEOUT_MS, None)],
        )

    def test_a_user_with_no_path_gets_one_that_expands(self):
        self.winreg.QueryValueEx.side_effect = FileNotFoundError
        self.assertTrue(w.add_to_path("C:\\odoo\\bin"))
        self.winreg.SetValueEx.assert_called_once_with(self.key, "Path", 0, 2, "C:\\odoo\\bin")

    def test_a_folder_there_already_in_any_case_is_left_alone(self):
        self.winreg.QueryValueEx.return_value = ("C:\\a;c:\\ODOO\\bin", 2)
        self.assertFalse(w.add_to_path("C:\\odoo\\bin"))
        self.winreg.SetValueEx.assert_not_called()
        self.assertEqual(self.broadcasts(), [])


class InstallTest(WindowsCase):
    def setUp(self):
        super().setUp()
        self.source = bundle(os.path.join(self.home, "tmp"))
        self.calls = []
        patches = [
            patch.object(w, "bundle_folder", return_value=self.source),
            patch.object(w, "add_to_path", side_effect=self.calls.append),
            patch.object(w.subprocess, "run", return_value=SimpleNamespace(returncode=0)),
        ]
        self.folder, self.path, self.run = [p.start() for p in patches]
        for p in patches:
            self.addCleanup(p.stop)

    def install(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = w.install()
        return code, out.getvalue(), err.getvalue()

    def test_it_copies_the_bundle_writes_the_launchers_adds_them_to_the_path_and_turns_the_login_entry_on(self):
        folder = os.path.join(self.root, "1.2.3")
        self.assertEqual(self.install(), (0, w.INSTALLED.format(folder=folder) + "\n", ""))
        self.assertEqual(sorted(os.listdir(self.root)), ["1.2.3", "bin"])
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "bin"))), ["odoo-dashboard.cmd", "odoo.cmd"])
        self.assertEqual(self.calls, [os.path.join(self.root, "bin")])
        self.run.assert_called_once_with(
            [os.path.join(folder, "python.exe"), "-m", "odoo_wrapper.dashboard", "--autostart", "on"], check=False
        )
        self.run.return_value.returncode = 1
        self.assertEqual(self.install()[0], 1)

    def test_only_a_bundle_installs(self):
        self.folder.return_value = None
        self.assertEqual(self.install(), (1, "", "ERROR: esto instala el paquete de Windows, y solo desde él\n"))
        self.assertFalse(os.path.exists(self.root))

    def test_inside_a_packaged_app_it_writes_nothing_and_a_denied_access_says_what_may_have_blocked_it(self):
        with patch.object(w, "packaged_app", return_value="Acme.App_x"):
            self.assertEqual(
                self.install(), (1, "", f"ERROR: no se pudo instalar: {w.PACKAGED.format(app='Acme.App_x')}\n")
            )
        self.assertFalse(os.path.exists(self.root))
        self.path.side_effect = denied()
        self.assertEqual(
            self.install(), (1, "", f"ERROR: no se pudo instalar: [Errno 13] Acceso denegado. {w.DENIED}\n")
        )
        self.run.assert_not_called()

    def test_the_module_runs_install_and_nothing_else(self):
        for argv, code in ((["w", "install"], 0), (["w"], 2), (["w", "other"], 2)):
            err = io.StringIO()
            with (
                patch.object(sys, "argv", argv),
                redirect_stdout(io.StringIO()),
                redirect_stderr(err),
                self.assertRaises(SystemExit) as exited,
            ):
                w.main()
            self.assertEqual(exited.exception.code, code)
            self.assertEqual(err.getvalue(), "" if code == 0 else w.USAGE + "\n")

    def test_module_entry_point(self):
        with (
            patch.object(sys, "argv", ["w"]),
            redirect_stderr(io.StringIO()),
            patch.dict(sys.modules),
            self.assertRaises(SystemExit),
        ):
            del sys.modules["odoo_wrapper.windows"]
            runpy.run_module("odoo_wrapper.windows", run_name="__main__")


if __name__ == "__main__":
    unittest.main()
