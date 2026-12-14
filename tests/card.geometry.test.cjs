"use strict";

const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const test = require("node:test");

function findBrowser() {
  const configured = process.env.CHROME_PATH || process.env.BROWSER_PATH;
  if (configured && process.env.BROWSER_PATH_ONLY === "1") {
    return fs.existsSync(configured) ? configured : null;
  }
  const candidates = [
    configured,
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ].filter(Boolean);
  return candidates.find((candidate) => fs.existsSync(candidate)) || null;
}

function measure(browser, width, height, mode = "grid") {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "udmc-geometry-"));
  try {
    const baseHarnessUrl = pathToFileURL(path.resolve(__dirname, "card.geometry.html"));
    baseHarnessUrl.searchParams.set("cardWidth", String(width));
    baseHarnessUrl.searchParams.set("mode", mode);
    const harnessUrl = baseHarnessUrl.href;
    const runAtWindowSize = (windowWidth, windowHeight) => {
      const run = spawnSync(browser, [
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--allow-file-access-from-files",
        `--user-data-dir=${profile}`,
        `--window-size=${windowWidth},${windowHeight}`,
        "--virtual-time-budget=4000",
        "--timeout=8000",
        "--dump-dom",
        harnessUrl,
      ], { encoding: "utf8", maxBuffer: 10 * 1024 * 1024, timeout: 30000 });
      assert.equal(run.status, 0, `browser harness failed: ${run.stderr}`);
      const failure = run.stdout.match(/data-failure="([^"]*)"/)?.[1];
      assert.ok(!failure, `browser harness reported failure: ${failure}`);
      const encoded = run.stdout.match(/data-geometry="([A-Za-z0-9+/=]+)"/)?.[1];
      assert.ok(
        encoded,
        `browser harness did not publish geometry: ${run.stdout.slice(0, 500)}`
      );
      return JSON.parse(Buffer.from(encoded, "base64").toString("utf8"));
    };

    let measured = runAtWindowSize(Math.max(500, width), height);
    if (width >= 500 && measured.viewport.width !== width) {
      measured = runAtWindowSize(width + (width - measured.viewport.width), height);
    }
    return measured;
  } finally {
    fs.rmSync(profile, { recursive: true, force: true });
  }
}

const browser = findBrowser();

test("M2 grid geometry: 50 adversarial devices render without horizontal overflow at 1920/3840/430", {
  skip: browser || process.env.REQUIRE_BROWSER === "1" ? false : "Chrome/Chromium unavailable",
}, () => {
  assert.ok(browser, "a browser is required when REQUIRE_BROWSER=1");
  for (const [width, height] of [[1920, 1080], [3840, 2160], [430, 932]]) {
    const measured = measure(browser, width, height);
    const expectedCardWidth = width < 500 ? width : measured.documentClientWidth;
    if (width >= 500) {
      assert.equal(measured.viewport.width, width, `browser viewport compensation missed ${width}px`);
    } else {
      assert.ok(measured.viewport.width >= 500, "430px is a card-width profile within the headless browser minimum viewport");
    }
    assert.equal(measured.mountWidth, expectedCardWidth, `browser did not honor ${width}px mount profile`);
    assert.equal(measured.cardWidth, expectedCardWidth, `browser did not honor ${width}px card profile`);
    assert.equal(measured.deviceCards, 50, `${width}px: all 50 sub-cards must render`);
    assert.equal(measured.shellMode, "grid", `${width}px: shell must render grid mode`);
    assert.equal(measured.wsCalls, 1, `${width}px: exactly one snapshot fetch`);
    for (const [surface, value] of Object.entries(measured.overflow)) {
      if (value === null || surface === "drawer") continue;
      assert.ok(value <= 0, `${width}px horizontal overflow on ${surface}: ${value}px`);
    }
    const expectedDrawer = Math.min(430, 0.94 * measured.viewport.width);
    assert.ok(measured.overflow.drawer !== null, `${width}px: drawer must open`);
    assert.ok(
      Math.abs(measured.overflow.drawer - expectedDrawer) <= 1,
      `${width}px: drawer width ${measured.overflow.drawer} != min(430px, 94vw)=${expectedDrawer}`
    );
    assert.deepEqual(
      measured.injection,
      { rawImg: false, rawScript: false, rawIframe: false, escapedImg: true, xssFlag: null },
      `${width}px: injection fixtures must render as escaped text`
    );
    // M4: wall mode — same no-overflow guarantee, tiles instead of cards.
    const wall = measure(browser, width, height, "wall");
    assert.equal(wall.deviceTiles, 50, `${width}px wall: all 50 tiles must render`);
    assert.equal(wall.deviceCards, 0, `${width}px wall: no grid cards in wall mode`);
    assert.equal(wall.shellMode, "wall", `${width}px wall: shell must render wall mode`);
    assert.equal(wall.wsCalls, 1, `${width}px wall: exactly one snapshot fetch`);
    for (const [surface, value] of Object.entries(wall.overflow)) {
      if (value === null || surface === "drawer") continue;
      assert.ok(value <= 0, `${width}px wall: horizontal overflow on ${surface}: ${value}px`);
    }
    assert.ok(
      wall.overflow.drawer !== null && wall.overflow.drawerOverflow <= 0,
      `${width}px wall: drawer must open without internal overflow`
    );
  }
});

test("required browser mode fails when the configured browser is unavailable", {
  skip: process.env.GEOMETRY_PROBE_CHILD === "1",
}, () => {
  const missingBrowser = path.join(os.tmpdir(), "uninus-browser-that-does-not-exist");
  const childEnv = {
    ...process.env,
    CHROME_PATH: missingBrowser,
    BROWSER_PATH: missingBrowser,
    BROWSER_PATH_ONLY: "1",
    REQUIRE_BROWSER: "1",
    GEOMETRY_PROBE_CHILD: "1",
  };
  delete childEnv.NODE_TEST_CONTEXT;
  // No --test-name-pattern here: that flag needs node >= 20, and the child
  // guard (GEOMETRY_PROBE_CHILD) already prevents this test from recursing.
  // The child runs the whole file; the geometry test fails on the missing
  // browser (REQUIRE_BROWSER=1) and this probe skips itself.
  const run = spawnSync(process.execPath, ["--test", __filename], {
    encoding: "utf8",
    env: childEnv,
  });
  assert.notEqual(run.status, 0, `required geometry mode silently accepted a missing browser: ${run.stdout}\n${run.stderr}`);
  assert.match(`${run.stdout}\n${run.stderr}`, /browser.+required|required.+browser/i);
});