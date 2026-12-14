"use strict";

// Comprehensive device-form regression test (real DOM). Drives headless Chrome
// over card.form.html — every field must sync to _deviceForm, save must emit the
// right add_device payload, and a prior validation error must not block a correct
// save. Reads the base64 data-form attribute the harness publishes (same pattern
// as card.geometry.test.cjs / card.focus.test.cjs).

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

const REQUIRE_BROWSER = process.env.REQUIRE_BROWSER === "1";
const browser = findBrowser();

test("device form: every field syncs + save payload + error recovery (real DOM)", { skip: !browser && !REQUIRE_BROWSER }, () => {
  assert.ok(browser, "no browser available");
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "udmc-form-"));
  try {
    const harnessUrl = pathToFileURL(path.resolve(__dirname, "card.form.html")).href;
    const run = spawnSync(
      browser,
      [
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--allow-file-access-from-files",
        `--user-data-dir=${profile}`,
        "--virtual-time-budget=8000",
        "--timeout=12000",
        "--dump-dom",
        harnessUrl,
      ],
      { encoding: "utf8", maxBuffer: 10 * 1024 * 1024, timeout: 45000 }
    );
    assert.equal(run.status, 0, `browser harness failed: ${run.stderr}`);
    const failure = run.stdout.match(/data-failure="([^"]*)"/)?.[1];
    assert.ok(!failure, `harness reported failure: ${failure}`);
    const encoded = run.stdout.match(/data-form="([A-Za-z0-9+/=]+)"/)?.[1];
    assert.ok(encoded, `harness did not publish data-form: ${run.stdout.slice(0, 400)}`);
    const data = JSON.parse(Buffer.from(encoded, "base64").toString("utf8"));
    const failed = data.results.filter((r) => !r.pass);
    assert.deepEqual(
      failed.map((r) => `${r.name} [${r.detail}]`),
      [],
      `form checks failed: ${data.passed}/${data.total} passed`
    );
    assert.ok(data.total >= 15, `expected a full field sweep, got ${data.total} checks`);
  } finally {
    fs.rmSync(profile, { recursive: true, force: true });
  }
});