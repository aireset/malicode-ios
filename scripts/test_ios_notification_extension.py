"""Exercise the command only against disposable synthetic bundles."""

import plistlib
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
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

    def pack(self, extra=(), *, ipa=False):
        path = self.archive.parent / ("Demo Export.ipa" if ipa else "MaliCode-unsigned.xcarchive.zip")
        root = self.app if ipa else self.archive
        prefix = Path("Payload") if ipa else Path()
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for source in root.rglob("*"):
                if source.is_file():
                    archive.write(source, prefix / source.relative_to(root.parent))
            for name, data in extra:
                archive.writestr(name, data)
        self.archive = path

    def test_display_name_is_optional_and_checks_the_app_not_the_extension(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"}, plistlib.FMT_BINARY)
        self.write(self.extension, {**self.service, "CFBundleDisplayName": "Notifications"})
        self.verify("--display-name", "MaliCode", "--version", "1.2.3", "--build", "42", "--reject-firebase-files")
        self.verify("--display-name", "private-example", error="app CFBundleDisplayName")
        self.verify()

    def test_display_name_requires_the_exact_nonempty_value(self):
        self.verify("--display-name", "MaliCode", error="app CFBundleDisplayName")
        for name in ("private-example", "malicode", "MaliCode ", "", 123):
            with self.subTest(name=name):
                self.write(self.app, {**self.app_info, "CFBundleDisplayName": name})
                self.verify("--display-name", "MaliCode", error="app CFBundleDisplayName")
        self.verify("--display-name", "  ", error="nonempty display name")

    def test_display_name_handles_localized_overrides_and_fallback_in_a_workflow_zip(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "Demo Móvel"})
        for locale, values, fmt in [
            ("pt-BR", {"CFBundleDisplayName": "Demo Móvel"}, plistlib.FMT_BINARY),
            ("de", {"NSCameraUsageDescription": "private-example"}, plistlib.FMT_XML),
        ]:
            folder = self.app / (locale + ".lproj")
            folder.mkdir()
            (folder / "InfoPlist.strings").write_bytes(plistlib.dumps(values, fmt=fmt))
        self.pack()
        self.verify("--display-name", "Demo Móvel")

    def test_display_name_rejects_an_override_in_the_ipa_without_extracting_it(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"})
        wrong = plistlib.dumps({"CFBundleDisplayName": "private-example"}, fmt=plistlib.FMT_BINARY)
        self.pack([("Payload/Demo App.app/en.lproj/InfoPlist.strings", wrong)], ipa=True)
        before = set(self.archive.parent.rglob("*"))
        self.verify()
        self.verify("--display-name", "MaliCode", error="localized CFBundleDisplayName")
        self.assertEqual(before, set(self.archive.parent.rglob("*")))

    def test_display_name_ignores_other_products_and_nested_resources(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"})
        self.pack([
            ("Payload/Demo App.app/PlugIns/Demo Notifications.appex/es.lproj/InfoPlist.strings", b"private-example"),
            ("SwiftSupport/en.lproj/InfoPlist.strings", b"private-example"),
        ], ipa=True)
        self.verify("--display-name", "MaliCode")

    def test_display_name_rejects_unreadable_localizations_only_when_requested(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"})
        name = "Test archive.xcarchive/Products/Applications/Demo App.app/Base.lproj/InfoPlist.strings"
        self.pack([(name, b"private-example")])
        self.verify()
        self.verify("--display-name", "MaliCode", error="InfoPlist.strings")

    def test_display_name_bounds_the_size_of_localized_metadata(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"})
        self.pack([("Payload/Demo App.app/pt.lproj/InfoPlist.strings", b" " * (1024 * 1024 + 1))], ipa=True)
        self.verify("--display-name", "MaliCode", error="1 MiB")

    def test_display_name_rejects_localization_links(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"})
        folder = self.app / "pt.lproj"
        folder.mkdir()
        (folder / "InfoPlist.strings").symlink_to(self.app / "Info.plist")
        self.verify("--display-name", "MaliCode", error="InfoPlist.strings")
        (folder / "InfoPlist.strings").unlink()
        folder.rmdir()
        folder.symlink_to(self.app.parent, target_is_directory=True)
        self.verify("--display-name", "MaliCode", error="localization")

    def test_display_name_checks_every_override_and_falls_back_to_the_app(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"})
        (self.app / "Base.lproj").mkdir()
        folder = self.app / "pt.lproj"
        folder.mkdir()
        strings = folder / "InfoPlist.strings"
        strings.write_bytes(plistlib.dumps({"CFBundleDisplayName": "MaliCode"}))
        self.verify("--display-name", "MaliCode")
        other = self.app / "en.lproj"
        other.mkdir()
        (other / "InfoPlist.strings").write_bytes(plistlib.dumps({"CFBundleDisplayName": ""}))
        self.verify("--display-name", "MaliCode", error="localized CFBundleDisplayName")

    def test_display_name_requires_dictionary_metadata(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"})
        folder = self.app / "pt.lproj"
        folder.mkdir()
        strings = folder / "InfoPlist.strings"
        strings.write_bytes(plistlib.dumps(["private-example"]))
        self.verify("--display-name", "MaliCode", error="dictionary")
        strings.write_bytes(b" " * (1024 * 1024 + 1))
        self.verify("--display-name", "MaliCode", error="1 MiB")

    def test_display_name_does_not_replace_identifier_or_extension_checks(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"})
        self.write(self.extension, {**self.service, "CFBundleVersion": "43"})
        self.pack(ipa=True)
        self.verify("--display-name", "MaliCode", error="Notification CFBundleVersion")
        self.verify("--display-name", "MaliCode", app_id="com.example.other", error="app CFBundleIdentifier")

    def test_display_name_can_be_combined_with_the_firebase_check(self):
        self.write(self.app, {**self.app_info, "CFBundleDisplayName": "MaliCode"})
        self.pack([("Payload/Demo App.app/FirebaseExample.bundle/resource", b"private-example")], ipa=True)
        self.verify("--display-name", "MaliCode")
        self.verify("--display-name", "MaliCode", "--reject-firebase-files", error="Firebase")

    def test_ipa_checks_only_the_exported_app_without_unpacking_it(self):
        self.pack([
            ("SwiftSupport/iphoneos/libswiftCore.dylib", b"private-example"),
            ("Symbols/Debug.app/Info.plist", b"not a plist"),
            ("Other/FirebaseDemo.bundle/Info.plist", b""),
        ], ipa=True)
        before = self.archive.read_bytes()
        self.verify("--version", "1.2.3", "--build", "42", "--reject-firebase-files")
        self.assertFalse((self.archive.parent / "Payload").exists())
        self.assertEqual(self.archive.read_bytes(), before)
        self.verify("--version", "2.0.0", error="CFBundleShortVersionString")
        self.verify("--build", "43", error="CFBundleVersion")
        self.verify(app_id=None, error="app CFBundleIdentifier")

    def test_ipa_requires_payload_even_when_it_contains_an_archive(self):
        self.pack()
        self.archive = self.archive.rename(self.archive.with_suffix(".ipa"))
        self.verify(error="Payload")

    def test_ipa_requires_a_single_direct_app(self):
        self.pack([("Payload/Second.app/Info.plist", b"private-example")], ipa=True)
        self.verify(error="one .app")

    def test_ipa_checks_the_embedded_notification_extension(self):
        self.write(self.extension, {**self.service, "CFBundleVersion": "43"})
        self.pack(ipa=True)
        self.verify(error="Notification CFBundleVersion")

    def test_ipa_requires_the_notification_extension(self):
        (self.extension / "Info.plist").unlink()
        self.pack(ipa=True)
        self.verify(error="PlugIns")

    def test_ipa_rejects_firebase_in_the_extension_only_when_requested(self):
        (self.extension / "GoogleService-Info.plist").write_bytes(b"private-example")
        self.pack(ipa=True)
        self.verify()
        self.verify("--reject-firebase-files", error="Google service configuration")

    def test_workflow_zip_reads_only_metadata_without_expanding_the_app(self):
        self.write(self.extension.parent / "Widget.appex", {
            "CFBundleIdentifier": APP_ID + ".widget",
            "NSExtension": {"NSExtensionPointIdentifier": "com.apple.widgetkit-extension"},
        })
        self.pack([("Test archive.xcarchive/dSYMs/Demo.app.dSYM/Contents/Info.plist", b"not a plist")])
        original = self.archive.parent / "Test archive.xcarchive"
        original.rename(original.with_suffix(".saved"))
        before = self.archive.read_bytes()
        self.verify("--version", "1.2.3", "--build", "42")
        self.assertFalse(original.exists())
        self.assertEqual(self.archive.read_bytes(), before)
        self.verify("--build", "43", error="CFBundleVersion")

    def test_firebase_check_accepts_the_product_and_ignores_unrelated_files(self):
        (self.app / "FirebaseGuide.txt").touch()
        (self.archive / "FirebaseDebug.bundle").mkdir()
        (self.archive / "FirebaseDebug.bundle" / "Info.plist").touch()
        self.verify("--reject-firebase-files")
        self.pack()
        self.verify("--reject-firebase-files", "--version", "1.2.3", "--build", "42")

    def test_firebase_check_leaves_the_metadata_only_command_available(self):
        (self.app / "GoogleService-Info.plist").write_bytes(b"private-example")
        self.verify()
        self.verify("--reject-firebase-files", error="Google service configuration")
        self.pack()
        self.verify()
        self.verify("--reject-firebase-files", error="Google service configuration")

    def test_firebase_check_finds_frameworks_without_directory_entries(self):
        framework = self.app / "Frameworks" / "FirebaseAnalytics.framework"
        framework.mkdir(parents=True)
        (framework / "private-example").touch()
        self.verify("--reject-firebase-files", error="Firebase framework")
        self.pack()
        before = self.archive.read_bytes()
        self.verify("--reject-firebase-files", error="Firebase framework")
        self.assertEqual(self.archive.read_bytes(), before)

    def test_firebase_check_recognizes_framework_variants_and_library_names(self):
        for name in ("FirebaseDemo.xcframework", "libFirebaseDemo.dylib", "libFirebaseDemo.a"):
            with self.subTest(name=name):
                library = self.app / name
                library.touch()
                self.verify("--reject-firebase-files", error="library")
                library.unlink()

    def test_firebase_check_distinguishes_the_app_from_adjacent_paths_in_a_zip(self):
        self.pack([
            ("Test archive.xcarchive/Products/Applications/Demo App.app.dSYM/FirebaseDemo.bundle/Info.plist", b""),
            ("__MACOSX/Test archive.xcarchive/GoogleService-Info.plist", b""),
        ])
        self.verify("--reject-firebase-files")

    def test_firebase_check_includes_nested_extension_resources(self):
        resource = self.extension / "FIREBASE_Demo.bundle"
        resource.mkdir()
        (resource / "private-example").touch()
        self.verify("--reject-firebase-files", error="resource bundle")
        self.pack()
        self.verify("--reject-firebase-files", error="resource bundle")

    def test_firebase_check_does_not_follow_links_outside_the_app(self):
        outside = self.archive.parent / "private-example"
        outside.mkdir()
        (outside / "GoogleService-Info.plist").touch()
        (self.app / "Media").symlink_to(outside, target_is_directory=True)
        self.verify("--reject-firebase-files")

    def test_firebase_check_still_requires_matching_build_numbers(self):
        self.write(self.extension, {**self.service, "CFBundleVersion": "43"})
        self.verify("--reject-firebase-files", error="Notification CFBundleVersion")
        self.pack()
        self.verify("--reject-firebase-files", error="Notification CFBundleVersion")

    def test_zip_keeps_the_extension_checks(self):
        self.write(self.extension, {**self.service, "CFBundleVersion": "43"})
        self.pack()
        self.verify(error="Notification CFBundleVersion")

    def test_zip_requires_one_archive_at_the_root(self):
        self.pack([("Other.xcarchive/Info.plist", b"private-example")])
        self.verify(error="one .xcarchive")

    def test_zip_requires_plugins(self):
        (self.extension / "Info.plist").unlink()
        self.pack()
        self.verify(error="PlugIns")

    def test_zip_requires_metadata_in_the_extension(self):
        (self.extension / "Info.plist").unlink()
        (self.extension / "Example.txt").write_bytes(b"private-example")
        self.pack()
        self.verify(error="Info.plist")

    def test_zip_reports_an_unreadable_artifact(self):
        self.archive = self.archive.parent / "Incomplete.zip"
        self.archive.write_bytes(b"private-example")
        self.verify(error="ZIP")

    def test_zip_rejects_ambiguous_metadata(self):
        self.pack()
        with zipfile.ZipFile(self.archive, "a") as archive:
            with self.assertWarns(UserWarning):
                name = (self.app / "Info.plist").relative_to(self.archive.parent).as_posix()
                archive.writestr(name, b"private-example")
        self.verify(error="duplicate")

    def test_zip_rejects_linked_bundle_metadata(self):
        info = self.extension / "Info.plist"
        link = zipfile.ZipInfo(info.relative_to(self.archive.parent).as_posix())
        link.create_system = 3
        link.external_attr = stat.S_IFLNK << 16
        data = info.read_bytes()
        info.unlink()
        self.pack([(link, data)])
        self.verify(error="Info.plist")

    def test_zip_rejects_oversized_bundle_metadata(self):
        (self.app / "Info.plist").write_bytes(b"x" * (1024 * 1024 + 1))
        self.pack()
        self.verify(error="Info.plist")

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
