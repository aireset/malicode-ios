// node --test scripts/sync-app-icon.test.mjs
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { inspectPng } from "./lib/png-bytes.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));

test("the Mali mark and the three iOS icon appearances resolve to 1024px artwork", () => {
  const app = join(root, "ios/OpenCode Mobile/OpenCode Mobile");
  const composer = join(app, "AppIcon.icon");
  const { groups } = JSON.parse(readFileSync(join(composer, "icon.json"), "utf8"));
  const mark = groups.find((group) => group.name === "Mali Mark");
  assert.ok(mark);
  const layer = mark.layers.find((item) => item.name === "Mark");
  assert.ok(layer);
  const artwork = inspectPng(readFileSync(join(composer, "Assets", layer["image-name"])));
  assert.deepEqual([artwork.width, artwork.height, artwork.alpha], [1024, 1024, true]);

  const catalog = join(app, "Assets.xcassets/AppIcon.appiconset");
  const { images } = JSON.parse(readFileSync(join(catalog, "Contents.json"), "utf8"));
  const slots = images.filter((image) => image.platform === "ios" && image.idiom === "universal");
  for (const appearance of ["default", "dark", "tinted"]) {
    const entry = slots.find((image) => {
      const style = image.appearances?.find((item) => item.appearance === "luminosity");
      return (style?.value ?? "default") === appearance;
    });
    assert.ok(entry, appearance);
    const { width, height, alpha } = inspectPng(readFileSync(join(catalog, entry.filename)));
    assert.deepEqual([width, height, alpha], [1024, 1024, false], appearance);
  }
});

test("launcher sync keeps the MaliCode iOS catalog and Icon Composer artwork intact", (t) => {
  if (spawnSync("rsvg-convert", ["--version"]).error?.code === "ENOENT") {
    return t.skip("Install librsvg to run the launcher generator");
  }

  // The generator resolves paths relative to its own module. The copy can
  // resolve this checkout's npm dependencies while writing to its own tree.
  const tmp = mkdtempSync(join(root, ".launcher-test-"));
  t.after(() => rmSync(tmp, { recursive: true, force: true }));
  for (const path of [
    "scripts/sync-app-icon.mjs",
    "scripts/lib/app-icon-source.mjs",
    "scripts/lib/png-bytes.mjs",
    "scripts/lib/utils.mjs",
    "app-icon/source.svg",
  ]) {
    cpSync(join(root, path), join(tmp, path));
  }

  const app = join(tmp, "ios/OpenCode Mobile/OpenCode Mobile");
  const files = [
    "AppIcon.icon/icon.json",
    "AppIcon.icon/Assets/body.png",
    "Assets.xcassets/AppIcon.appiconset/Contents.json",
    "Assets.xcassets/AppIcon.appiconset/icon-1024.png",
    "Assets.xcassets/AppIcon.appiconset/icon-tinted-1024.png",
  ];
  for (const file of files) {
    mkdirSync(dirname(join(app, file)), { recursive: true });
    writeFileSync(join(app, file), `keep ${file}`);
  }
  const before = readdirSync(app, { recursive: true }).sort();
  execFileSync(process.execPath, [join(tmp, "scripts/sync-app-icon.mjs")], { cwd: tmp });

  const android = join(tmp, "android/app/src/main/res");
  assert.match(readFileSync(join(android, "drawable/ic_launcher_foreground.xml"), "utf8"), /<vector/);
  assert.ok(readFileSync(join(android, "mipmap-mdpi/ic_launcher.png")).length > 0);
  for (const file of files) {
    assert.ok(readFileSync(join(app, file)).equals(Buffer.from(`keep ${file}`)), file);
  }
  assert.deepEqual(readdirSync(app, { recursive: true }).sort(), before);
});
