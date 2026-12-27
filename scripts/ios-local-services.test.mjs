// node --test scripts/ios-local-services.test.mjs
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const ios = fileURLToPath(new URL("../ios/OpenCode Mobile/", import.meta.url));
const project = join(ios, "OpenCode Mobile.xcodeproj");
const pbx = readFileSync(join(project, "project.pbxproj"), "utf8");

test("the iOS app links its core packages without the Firebase SDK or symbol uploader", () => {
  const lock = join(project, "project.xcworkspace/xcshareddata/swiftpm/Package.resolved");
  const { pins } = JSON.parse(readFileSync(lock, "utf8"));
  assert.ok(pins.some((pin) => pin.identity === "factory"));
  assert.ok(pins.every((pin) => !/firebase|app-check|googleappmeasurement/i.test(pin.identity)));
  assert.ok(pbx.includes("productName = FactoryKit;"));
  assert.ok(pbx.includes("productName = OpenCodeKit;"));
  assert.ok(!/firebase|crashlytics/i.test(pbx));
});

test("the synchronized app folder excludes the service plist from every configuration", () => {
  const excluded = [...pbx.matchAll(/membershipExceptions = \(([^)]*)\);/g)];
  assert.ok(excluded.some(([, files]) => files.includes("GoogleService-Info.plist")));
  assert.equal(pbx.match(/GoogleService-Info\.plist/g)?.length, 1);
});

test("no build configuration imports the SDK or starts the legacy feedback transport", () => {
  const sources = ["OpenCode Mobile", "OpenCode Mobile Notifications", "../OpenCodeKit/Sources"];
  const found = [];
  for (const folder of sources) {
    const root = join(ios, folder);
    for (const file of readdirSync(root, { recursive: true })) {
      if (!file.endsWith(".swift")) continue;
      const source = readFileSync(join(root, file), "utf8");
      if (/\bimport\s+Firebase\w*|\bFirebaseFeedbackRESTSubmitter\b/.test(source)) {
        found.push(join(folder, file));
      }
    }
  }
  assert.deepEqual(found, []);
});
