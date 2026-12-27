#!/usr/bin/env node
// This source belongs to the Android launcher. MaliCode for iOS maintains
// its own artwork in the asset catalog and Icon Composer package.
// See docs/design-system/app-icon.md.
import { existsSync, readFileSync, writeFileSync, mkdirSync, unlinkSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { applyCircularAlpha, decodePng, encodePng } from "./lib/png-bytes.mjs";
import {
  GLASS_FILL,
  SOURCE_SVG,
  buildFlattenedSvg,
  deriveInsetSquareTransform,
  ensureRsvg,
  parseSource,
  renderPng,
  svgTransformToAndroid,
} from "./lib/app-icon-source.mjs";

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const ANDROID_RES = join(REPO_ROOT, "android/app/src/main/res");

function fail(msg) {
  console.error(`app-icon: ${msg}`);
  process.exit(1);
}

function splitLayers(paths) {
  const norm = (f) => f.trim().toUpperCase();
  const glass = paths.filter((p) => norm(p.fill) === GLASS_FILL);
  const body = paths.filter((p) => norm(p.fill) !== GLASS_FILL);
  if (body.length === 0) fail("source.svg: glyph has no body paths (non-#F1ECEC fills)");
  if (glass.length === 0) fail("source.svg: glyph has no glass cap (fill #F1ECEC)");
  return { body, glass };
}

function androidVectorXml({ transform, paths, fillFor }) {
  const { translateX, translateY, scaleX, scaleY } = svgTransformToAndroid(transform);
  const pathsXml = paths
    .map((p) => {
      const fill = fillFor ? fillFor(p) : p.fill;
      return `    <path\n        android:pathData="${p.d}"\n        android:fillColor="${fill}" />`;
    })
    .join("\n");
  return `<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="240"
    android:viewportHeight="300">
  <group android:scaleX="${scaleX}"
      android:scaleY="${scaleY}"
      android:translateX="${translateX}"
      android:translateY="${translateY}">
${pathsXml}
  </group>
</vector>
`;
}

function writeAndroidRes(relativePath, contents) {
  const out = join(ANDROID_RES, relativePath);
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, contents, "utf8");
}

function writeAndroidForeground(parsed) {
  writeAndroidRes("drawable/ic_launcher_foreground.xml", androidVectorXml(parsed));
}

function writeAndroidBackgroundColor({ backgroundFill }) {
  writeAndroidRes(
    "values/ic_launcher_background.xml",
    `<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="ic_launcher_background">${backgroundFill}</color>
</resources>
`,
  );
}

function writeAndroidMonochrome(parsed) {
  writeAndroidRes(
    "drawable/ic_launcher_monochrome.xml",
    androidVectorXml({
      ...parsed,
      fillFor: () => "#FFFFFF",
    }),
  );
}

// Splash uses app chrome (`background-base` / light ink), not the launcher
// tile `#070707`. Light mode darkens the glass cap so it still reads on
// `#F8F8F8`; dark mode keeps the source two-tone.
const SPLASH_BACKGROUND_LIGHT = "#F8F8F8";
const SPLASH_BACKGROUND_DARK = "#1C1C1C";
const SPLASH_GLASS_LIGHT = "#171311";

function writeAndroidSplash(parsed) {
  const { body, glass } = splitLayers(parsed.paths);
  const bodyFill = body[0].fill;
  const glassFill = glass[0].fill;
  writeAndroidRes(
    "values/splash_colors.xml",
    `<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="splash_background">${SPLASH_BACKGROUND_LIGHT}</color>
    <color name="splash_glyph_body">${bodyFill}</color>
    <color name="splash_glyph_glass">${SPLASH_GLASS_LIGHT}</color>
</resources>
`,
  );
  writeAndroidRes(
    "values-night/splash_colors.xml",
    `<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="splash_background">${SPLASH_BACKGROUND_DARK}</color>
    <color name="splash_glyph_body">${bodyFill}</color>
    <color name="splash_glyph_glass">${glassFill}</color>
</resources>
`,
  );
  writeAndroidRes(
    "drawable/ic_splash.xml",
    androidVectorXml({
      ...parsed,
      fillFor: (p) =>
        p.fill.trim().toUpperCase() === GLASS_FILL.toUpperCase()
          ? "@color/splash_glyph_glass"
          : "@color/splash_glyph_body",
    }),
  );
}

function writeAndroidAdaptive() {
  const adaptive = `<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background"/>
    <foreground android:drawable="@drawable/ic_launcher_foreground"/>
    <monochrome android:drawable="@drawable/ic_launcher_monochrome"/>
</adaptive-icon>
`;
  const outDir = join(ANDROID_RES, "mipmap-anydpi-v26");
  mkdirSync(outDir, { recursive: true });
  writeFileSync(join(outDir, "ic_launcher.xml"), adaptive, "utf8");
  writeFileSync(join(outDir, "ic_launcher_round.xml"), adaptive, "utf8");
}

function writeAndroidLegacyMipmaps(squareSvg) {
  const densities = [
    ["mipmap-mdpi", 48],
    ["mipmap-hdpi", 72],
    ["mipmap-xhdpi", 96],
    ["mipmap-xxhdpi", 144],
    ["mipmap-xxxhdpi", 192],
  ];
  for (const [folder, size] of densities) {
    const dir = join(ANDROID_RES, folder);
    mkdirSync(dir, { recursive: true });
    for (const name of ["ic_launcher", "ic_launcher_round"]) {
      const png = join(dir, `${name}.png`);
      const webp = join(dir, `${name}.webp`);
      renderPng(squareSvg, png, size);
      const decoded = decodePng(readFileSync(png));
      applyCircularAlpha(decoded.rgba, decoded.width, decoded.height);
      writeFileSync(png, encodePng(decoded.rgba, decoded.width, decoded.height, { alpha: true }));
      if (existsSync(webp)) unlinkSync(webp);
    }
  }
}

function main() {
  try {
    run();
  } catch (err) {
    fail(err.message);
  }
}

function run() {
  if (!existsSync(SOURCE_SVG)) fail(`source SVG not found: ${SOURCE_SVG}`);
  ensureRsvg();

  const src = readFileSync(SOURCE_SVG, "utf8");
  const parsed = parseSource(src);

  writeAndroidForeground(parsed);
  writeAndroidMonochrome(parsed);
  writeAndroidBackgroundColor(parsed);
  writeAndroidAdaptive();
  writeAndroidSplash(parsed);
  // FAD / aapt / pre-26 launchers show these PNGs unmasked. Keep the
  // adaptive layers full-bleed; only the fallback rasters get a pixel
  // circle (SVG clipPath tessellates into a polygon).
  writeAndroidLegacyMipmaps(
    buildFlattenedSvg(parsed, deriveInsetSquareTransform(parsed)),
  );

  console.log("app-icon: synced Android adaptive icon + splash from app-icon/source.svg");
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  main();
}