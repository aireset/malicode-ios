// node --test scripts/ios-branding.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";
import { LANGUAGES } from "./l10n/languages.mjs";
import { IOS_INFOPLIST_CATALOG, readCatalog, readInfoPlistStrings } from "./l10n/strings.mjs";

const locales = ["en", ...LANGUAGES.map((language) => language.ios)];

function checkName(catalog, key) {
  for (const locale of locales) {
    const text = catalog.strings[key]?.localizations?.[locale]?.stringUnit?.value;
    assert.ok(text?.includes("MaliCode"), `${key} (${locale}) should identify MaliCode`);
    assert.ok(!text.includes("OpenCode Mobile"), `${key} (${locale}) still names the old app`);
  }
}

test("onboarding and the lock screen identify the iOS app in every supported language", () => {
  const catalog = readCatalog();
  for (const key of [
    "connection.onboarding.body",
    "onboarding.unofficial.body",
    "privacy_cover.title",
    "privacy_cover.locked_label",
    "app_lock.prompt_title",
  ]) {
    checkName(catalog, key);
  }
});

test("iOS permission prompts identify the same app as their English plist fallback", () => {
  const catalog = readCatalog(IOS_INFOPLIST_CATALOG);
  const english = readInfoPlistStrings();
  for (const key of [
    "NSCameraUsageDescription",
    "NSFaceIDUsageDescription",
    "NSMicrophoneUsageDescription",
    "NSPhotoLibraryAddUsageDescription",
    "NSSpeechRecognitionUsageDescription",
  ]) {
    checkName(catalog, key);
    assert.equal(catalog.strings[key].localizations.en.stringUnit.value, english[key], key);
  }
});
