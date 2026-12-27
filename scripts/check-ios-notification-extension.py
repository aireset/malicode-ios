"""Read an iOS archive folder, workflow ZIP or exported IPA without loading the application or extension."""

import argparse
import plistlib
import re
import stat
import sys
import zipfile
import zlib
from pathlib import Path
from xml.parsers.expat import ExpatError

POINT = "com.apple.usernotifications.service"
APP_ID = "br.com.grupomali.malicode"


class ArchiveError(Exception):
    """A structural error safe to show without revealing paths or plist values."""


def is_link(path):
    if isinstance(path, Path):
        return path.is_symlink()
    # zipfile.Path.is_symlink does not identify links on all Python versions.
    try:
        entry = path.root.getinfo(path.at)
    except KeyError:
        # Older Python versions infer parent directories without a ZIP entry.
        return False
    return stat.S_ISLNK(entry.external_attr >> 16)


def bundles(root, folders, suffix):
    for folder in folders:
        root = root / folder
        if is_link(root) or not root.is_dir():
            raise ArchiveError(f"Expected a {folder} directory.")
    return [item for item in root.iterdir() if Path(item.name).suffix == suffix]


def read_info(bundle):
    info = bundle / "Info.plist"
    kind = Path(bundle.name).suffix
    if is_link(bundle) or not bundle.is_dir() or is_link(info) or not info.exists() or not info.is_file():
        raise ArchiveError(f"Expected a local {kind} bundle with Info.plist.")
    return read_plist(info, f"{kind} Info.plist")


def read_plist(info, label):
    if not isinstance(info, Path) and info.root.getinfo(info.at).file_size > 1024 * 1024:
        raise ArchiveError(f"The archived {info.name} exceeds 1 MiB.")
    try:
        with info.open("rb") as source:
            data = plistlib.load(source)
    except (plistlib.InvalidFileException, ValueError, TypeError, ExpatError, OverflowError):
        raise ArchiveError(f"Invalid {label}.") from None
    if not isinstance(data, dict):
        raise ArchiveError(f"Expected a dictionary in the {label}.")
    return data


def check_display_name(bundle, info, expected):
    if info.get("CFBundleDisplayName") != expected:
        raise ArchiveError("Unexpected app CFBundleDisplayName.")

    # Only direct localizations belong to the app. Extensions and embedded frameworks have their own names.
    for folder in bundle.iterdir():
        if not folder.name.endswith(".lproj"):
            continue
        if is_link(folder) or not folder.is_dir():
            raise ArchiveError("Expected a local app localization directory.")
        strings = folder / "InfoPlist.strings"
        if is_link(strings):
            raise ArchiveError("Expected a local InfoPlist.strings file.")
        if not strings.exists():
            continue
        if not strings.is_file():
            raise ArchiveError("Expected a local InfoPlist.strings file.")
        if isinstance(strings, Path) and strings.stat().st_size > 1024 * 1024:
            raise ArchiveError("The local InfoPlist.strings exceeds 1 MiB.")
        values = read_plist(strings, "InfoPlist.strings")
        if values.get("CFBundleDisplayName", expected) != expected:
            raise ArchiveError("Unexpected localized CFBundleDisplayName.")


def product_names(app):
    if not isinstance(app, Path):
        # ZIPs can omit directory entries. A framework may appear only as a parent in a file name.
        for member in app.root.namelist():
            if member.startswith(app.at):
                yield from member[len(app.at):].split("/")
        return

    pending = [app]
    while pending:
        for child in pending.pop().iterdir():
            yield child.name
            if not child.is_symlink() and child.is_dir():
                pending.append(child)


def check_firebase_files(app):
    for item in product_names(app):
        name = item.lower()
        if name == "googleservice-info.plist":
            raise ArchiveError("Found a Google service configuration file in the app.")
        if name.startswith(("firebase", "libfirebase")) and name.endswith(
            (".framework", ".xcframework", ".bundle", ".dylib", ".a")
        ):
            raise ArchiveError("Found a Firebase framework, library or resource bundle in the app.")


def check(archive, app_id, version, build, *, reject_firebase_files, display_name=None):
    if Path(archive.name).suffix != ".xcarchive" or is_link(archive) or not archive.is_dir():
        raise ArchiveError("Expected a local, unpacked .xcarchive directory.")
    check_product(
        archive, ("Products", "Applications"), app_id, version, build,
        reject_firebase_files=reject_firebase_files, display_name=display_name,
    )


def check_product(root, folders, app_id, version, build, *, reject_firebase_files, display_name=None):
    apps = bundles(root, folders, ".app")
    if len(apps) != 1:
        raise ArchiveError(f"Expected exactly one .app in {'/'.join(folders)}.")
    app = read_info(apps[0])
    if app.get("CFBundleIdentifier") != app_id:
        raise ArchiveError("Unexpected app CFBundleIdentifier.")

    services = []
    for bundle in bundles(apps[0], ("PlugIns",), ".appex"):
        info = read_info(bundle)
        extension = info.get("NSExtension")
        if isinstance(extension, dict) and extension.get("NSExtensionPointIdentifier") == POINT:
            services.append(info)
        elif info.get("CFBundleIdentifier") == app_id + ".NotificationService":
            raise ArchiveError("Unexpected notification NSExtensionPointIdentifier.")
    if len(services) != 1:
        raise ArchiveError("Expected exactly one notification service extension.")
    if services[0].get("CFBundleIdentifier") != app_id + ".NotificationService":
        raise ArchiveError("Unexpected notification CFBundleIdentifier.")

    for key, expected, pattern in (
        ("CFBundleShortVersionString", version, r"[0-9]+\.[0-9]+\.[0-9]+"),
        ("CFBundleVersion", build, r"[0-9]+"),
    ):
        value = app.get(key)
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise ArchiveError(f"Invalid app {key} for the MaliCode archive.")
        if expected is not None and value != expected:
            raise ArchiveError(f"App {key} differs from the requested value.")
        if services[0].get(key) != value:
            raise ArchiveError(f"Notification {key} differs from the app.")

    if display_name is not None:
        check_display_name(apps[0], app, display_name)
    if reject_firebase_files:
        check_firebase_files(apps[0])


def check_zip(path, app_id, version, build, *, reject_firebase_files, display_name=None):
    if sys.version_info < (3, 9):
        raise ArchiveError("Reading a ZIP requires Python 3.9 or later.")
    if path.is_symlink() or not path.is_file():
        raise ArchiveError("Expected a local archive ZIP.")
    try:
        with zipfile.ZipFile(path) as source:
            names = source.namelist()
            if len(set(names)) != len(names):
                raise ArchiveError("The ZIP contains duplicate entries.")
            root = zipfile.Path(source)
            if path.suffix.lower() == ".ipa":
                check_product(
                    root, ("Payload",), app_id, version, build,
                    reject_firebase_files=reject_firebase_files, display_name=display_name,
                )
                return
            roots = bundles(root, (), ".xcarchive")
            if len(roots) != 1:
                raise ArchiveError("Expected exactly one .xcarchive at the root of the ZIP.")
            check(
                roots[0], app_id, version, build,
                reject_firebase_files=reject_firebase_files, display_name=display_name,
            )
    except (zipfile.BadZipFile, RuntimeError, EOFError, zlib.error):
        raise ArchiveError("Could not read the archive ZIP.") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--app-id", default=APP_ID, help="Expected app bundle ID")
    parser.add_argument("--display-name", help="Expected app CFBundleDisplayName, including localized overrides")
    parser.add_argument("--version", help="Expected marketing version (MAJOR.MINOR.PATCH)")
    parser.add_argument("--build", help="Expected numeric build number")
    parser.add_argument(
        "--reject-firebase-files",
        action="store_true",
        help="Also reject GoogleService-Info.plist and Firebase frameworks, libraries or bundles by name in the app",
    )
    args = parser.parse_args()
    try:
        if not re.fullmatch(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", args.app_id):
            raise ArchiveError("Expected an app bundle ID in reverse DNS notation.")
        if args.display_name is not None and not args.display_name.strip():
            raise ArchiveError("Expected a nonempty display name.")
        verify = check_zip if args.archive.suffix.lower() in (".zip", ".ipa") else check
        verify(
            args.archive, args.app_id, args.version, args.build,
            reject_firebase_files=args.reject_firebase_files, display_name=args.display_name,
        )
    except ArchiveError as error:
        print(error, file=sys.stderr)
        return 1
    except OSError:
        print("Could not read the archive.", file=sys.stderr)
        return 1
    print("App and notification extension identifiers, version and build match.")
    if args.display_name is not None:
        print("App display name matches in the base and localized metadata.")
    if args.reject_firebase_files:
        print("No matching Firebase file names found in the app.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
