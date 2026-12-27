"""Read an unpacked iOS archive without loading the application or extension."""

import argparse
import plistlib
import re
import sys
from pathlib import Path
from xml.parsers.expat import ExpatError

POINT = "com.apple.usernotifications.service"
APP_ID = "br.com.grupomali.malicode"


class ArchiveError(Exception):
    """A structural error safe to show without revealing paths or plist values."""


def bundles(root, folders, suffix):
    for folder in folders:
        root = root / folder
        if root.is_symlink() or not root.is_dir():
            raise ArchiveError(f"Expected an unpacked {folder} directory.")
    return [item for item in root.iterdir() if item.suffix == suffix]


def read_info(bundle):
    info = bundle / "Info.plist"
    if bundle.is_symlink() or not bundle.is_dir() or info.is_symlink() or not info.is_file():
        raise ArchiveError(f"Expected a local {bundle.suffix} bundle with Info.plist.")
    try:
        with info.open("rb") as source:
            data = plistlib.load(source)
    except (plistlib.InvalidFileException, ValueError, TypeError, ExpatError, OverflowError):
        raise ArchiveError(f"Invalid {bundle.suffix} Info.plist.") from None
    if not isinstance(data, dict):
        raise ArchiveError(f"Expected a dictionary in the {bundle.suffix} Info.plist.")
    return data


def check(archive, app_id, version, build):
    if archive.suffix != ".xcarchive" or archive.is_symlink() or not archive.is_dir():
        raise ArchiveError("Expected a local, unpacked .xcarchive directory.")
    apps = bundles(archive, ("Products", "Applications"), ".app")
    if len(apps) != 1:
        raise ArchiveError("Expected exactly one .app in Products/Applications.")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--app-id", default=APP_ID, help="Expected app bundle ID")
    parser.add_argument("--version", help="Expected marketing version (MAJOR.MINOR.PATCH)")
    parser.add_argument("--build", help="Expected numeric build number")
    args = parser.parse_args()
    try:
        if not re.fullmatch(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", args.app_id):
            raise ArchiveError("Expected an app bundle ID in reverse DNS notation.")
        check(args.archive, args.app_id, args.version, args.build)
    except ArchiveError as error:
        print(error, file=sys.stderr)
        return 1
    except OSError:
        print("Could not read the archive.", file=sys.stderr)
        return 1
    print("App and notification extension identifiers, version and build match.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
