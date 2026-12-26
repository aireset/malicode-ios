"""Exercise the command only against disposable synthetic bundles."""

import plistlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("check-ios-notification-extension.py")
APP_ID = "com.example.demo"


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.archive = Path(folder.name) / "Test archive.xcarchive"
        self.app = self.archive / "Products" / "Applications" / "Demo App.app"
        self.extension = self.app / "PlugIns" / "Demo Notifications.appex"
        self.app_info = {
            "CFBundleIdentifier": APP_ID,
            "CFBundleShortVersionString": "1.2.3",
            "CFBundleVersion": "42",
        }
        self.service = {
            **self.app_info,
            "CFBundleIdentifier": APP_ID + ".NotificationService",
            "NSExtension": {"NSExtensionPointIdentifier": "com.apple.usernotifications.service"},
        }
        self.write(self.app, self.app_info)
        self.write(self.extension, self.service, plistlib.FMT_BINARY)

    def write(self, bundle, info, fmt=plistlib.FMT_XML):
        bundle.mkdir(parents=True, exist_ok=True)
        (bundle / "Info.plist").write_bytes(plistlib.dumps(info, fmt=fmt))

    def verify(self, *args, error=None, app_id=APP_ID):
        command = [sys.executable, str(SCRIPT), str(self.archive)]
        if app_id is not None:
            command.extend(["--app-id", app_id])
        result = subprocess.run([*command, *args], capture_output=True, text=True, timeout=10)
        self.assertNotIn(str(self.archive), result.stderr + result.stdout)
        self.assertNotIn("private-example", result.stderr + result.stdout)
        if error is None:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("match", result.stdout)
            self.assertEqual(result.stderr, "")
            return
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn(error, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_xml_and_binary_do_not_change_the_archive(self):
        def contents():
            return {p: p.read_bytes() for p in self.archive.rglob("*") if p.is_file()}

        before = contents()
        self.verify("--version", "1.2.3", "--build", "42")
        self.assertEqual(contents(), before)

    def test_unrelated_extension_is_not_a_second_service(self):
        self.write(self.extension.parent / "Widget.appex", {
            "CFBundleIdentifier": APP_ID + ".widget",
            "NSExtension": {"NSExtensionPointIdentifier": "com.apple.widgetkit-extension"},
        })
        self.verify()

    def test_default_rejects_another_app_id(self):
        self.verify(error="app CFBundleIdentifier", app_id=None)

    def test_expected_release_values(self):
        self.verify("--version", "2.0.0", error="CFBundleShortVersionString")
        self.verify("--build", "43", error="CFBundleVersion")
        self.verify(app_id="", error="bundle ID")

    def test_app_missing_or_ambiguous(self):
        self.write(self.app.parent / "Second.app", self.app_info)
        self.verify(error="one .app")
        self.app.rename(self.app.with_suffix(".old"))
        (self.app.parent / "Second.app").rename(self.app.parent / "Second.old")
        self.verify(error="one .app")

    def test_extension_missing_or_ambiguous(self):
        self.write(self.extension.parent / "Second.appex", self.service)
        self.verify(error="one notification")
        self.extension.parent.rename(self.app / "Disabled")
        self.verify(error="PlugIns")
        self.extension.parent.mkdir()
        self.verify(error="one notification")

    def test_other_service_id(self):
        self.write(self.extension, {**self.service, "CFBundleIdentifier": "private-example"})
        self.verify(error="notification CFBundleIdentifier")

    def test_extension_point(self):
        for value in ("private-example", {}, {"NSExtensionPointIdentifier": "com.apple.share-services"}):
            with self.subTest(value=value):
                self.write(self.extension, {**self.service, "NSExtension": value})
                self.verify(error="NSExtensionPointIdentifier")

    def test_missing_and_different_versions(self):
        for key in ("CFBundleShortVersionString", "CFBundleVersion"):
            with self.subTest(key=key):
                self.write(self.extension, {k: v for k, v in self.service.items() if k != key})
                self.verify(error=key)
                self.write(self.extension, {**self.service, key: "private-example"})
                self.verify(error=key)

    def test_both_bundles_have_the_same_invalid_value(self):
        for key, value in (("CFBundleVersion", ""), ("CFBundleVersion", 42),
                           ("CFBundleShortVersionString", "$(MARKETING_VERSION)")):
            with self.subTest(key=key, value=value):
                self.write(self.app, {**self.app_info, key: value})
                self.write(self.extension, {**self.service, key: value})
                self.verify(error=key)

    def test_bad_or_absent_plist(self):
        path = self.extension / "Info.plist"
        for data in (b"private-example", b"<plist><dict>", b"bplist00", plistlib.dumps([])):
            with self.subTest(data=data):
                path.write_bytes(data)
                self.verify(error="Info.plist")
        path.unlink()
        self.verify(error="Info.plist")

    def test_rejects_links_to_other_bundles(self):
        path = self.extension / "Info.plist"
        target = self.archive.parent / "Elsewhere.plist"
        path.rename(target)
        path.symlink_to(target)
        self.verify(error="Info.plist")
        path.unlink()
        target.rename(path)
        directory = self.archive.parent / "Detached"
        self.extension.parent.rename(directory)
        self.extension.parent.symlink_to(directory, target_is_directory=True)
        self.verify(error="PlugIns")

    def test_packed_file_cannot_be_checked_as_a_directory(self):
        self.archive = self.archive.parent / "Packed.xcarchive"
        self.archive.write_bytes(b"private-example")
        self.verify(error="unpacked")


if __name__ == "__main__":
    unittest.main()
