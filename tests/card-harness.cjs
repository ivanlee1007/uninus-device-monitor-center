"use strict";
const assert = require("node:assert/strict");
const path = require("node:path");

function decode(text) {
  return String(text ?? "")
    .replaceAll("&quot;", '"')
    .replaceAll("&#39;", "'")
    .replaceAll("&lt;", "<")
    .replaceAll("&gt;", ">")
    .replaceAll("&amp;", "&");
}

class FakeControl {
  constructor(attributes = {}) {
    this.dataset = attributes.dataset || {};
    this.value = attributes.value || "";
    this.checked = attributes.checked === true;
    this.className = attributes.className || "";
    this.tagName = attributes.tagName || "DIV";
    this.id = attributes.id || "";
    this.listeners = new Map();
    this.isConnected = true;
    this.children = [];
    this.parentNode = null;
    this.focusCount = 0;
    this.caret = null;
  }
  addEventListener(type, listener) {
    const list = this.listeners.get(type) || [];
    list.push(listener);
    this.listeners.set(type, list);
  }
  removeEventListener(type, listener) {
    const list = this.listeners.get(type) || [];
    this.listeners.set(type, list.filter((item) => item !== listener));
  }
  appendChild(child) {
    if (child.parentNode && child.parentNode !== this) {
      child.parentNode.children = child.parentNode.children.filter((item) => item !== child);
    }
    this.children.push(child);
    child.parentNode = this;
    child.isConnected = true;
    return child;
  }
  dispatchEvent(event) {
    const list = this.listeners.get(event && event.type) || [];
    for (const listener of list) {
      listener({ target: this, currentTarget: this, preventDefault() {}, ...event });
    }
    return true;
  }
  fire(type, event = {}) {
    this.dispatchEvent({ type, ...event });
  }
  click() {
    return this.dispatchEvent({ type: "click", currentTarget: this });
  }
  keydown(key) {
    let prevented = false;
    this.dispatchEvent({
      type: "keydown",
      key,
      preventDefault() { prevented = true; },
    });
    return prevented;
  }
  focus() {
    this.focusCount += 1;
    global.document.activeElement = this;
  }
  setSelectionRange(start, end) {
    this.caret = { start, end };
  }
}

class FakeShadowRoot {
  constructor() {
    this._innerHTML = "";
    this.controls = [];
  }
  set innerHTML(value) {
    this._innerHTML = value;
    this.controls.forEach((control) => { control.isConnected = false; });
    this.controls = [];
    // Device sub-card buttons and wall tiles (drawer opens from these);
    // className keeps the FULL class token list (arrange/offline states).
    for (const match of value.matchAll(/<button\b[^>]*class="(device-card[^"]*|tile[^"]*)"[^>]*>/g)) {
      const attrs = match[0];
      const control = new FakeControl({
        tagName: "BUTTON",
        className: match[1],
        dataset: {
          subentryId: decode(attrs.match(/data-subentry-id="([^"]*)"/)?.[1]),
          deviceId: decode(attrs.match(/data-device-id="([^"]*)"/)?.[1]),
        },
      });
      this.controls.push(control);
    }
    // M5: alert-rule test buttons inside the drawer (data-rule-id).
    for (const match of value.matchAll(/<button\b[^>]*class="alert-test"[^>]*>/g)) {
      const attrs = match[0];
      const control = new FakeControl({
        tagName: "BUTTON",
        className: "alert-test",
        dataset: { ruleId: decode(attrs.match(/data-rule-id="([^"]*)"/)?.[1]) },
      });
      this.controls.push(control);
    }
    // M6: group filter chips (data-group). Captured WITH the id when
    // present (the clear button) so one control serves both the class and
    // the #id query — the id pass below then dedupes against it.
    for (const match of value.matchAll(/<button\b[^>]*class="(group-chip[^"]*)"[^>]*>/g)) {
      const attrs = match[0];
      const control = new FakeControl({
        tagName: "BUTTON",
        className: match[1],
        id: decode(attrs.match(/\bid="([^"]*)"/)?.[1] || ""),
        dataset: { group: decode(attrs.match(/data-group="([^"]*)"/)?.[1]) },
      });
      this.controls.push(control);
    }
    // M7: KPI level/alert filter chips (data-sev / data-alerts).
    for (const match of value.matchAll(/<button\b[^>]*class="(kpi[^"]*kpi-chip[^"]*)"[^>]*>/g)) {
      const attrs = match[0];
      const control = new FakeControl({
        tagName: "BUTTON",
        className: match[1],
        id: decode(attrs.match(/\bid="([^"]*)"/)?.[1] || ""),
        dataset: {
          sev: decode(attrs.match(/data-sev="([^"]*)"/)?.[1] || ""),
          alerts: decode(attrs.match(/data-alerts="([^"]*)"/)?.[1] || ""),
        },
      });
      this.controls.push(control);
    }
    // The shell wrapper carries data-mode / data-width (plus the M4
    // arrange class — captured via the full token list).
    for (const match of value.matchAll(/<div\b[^>]*class="(shell[^"]*)"[^>]*>/g)) {
      const attrs = match[0];
      const control = new FakeControl({
        className: match[1],
        dataset: { mode: decode(attrs.match(/data-mode="([^"]*)"/)?.[1]) },
      });
      this.controls.push(control);
    }
    // v0.8.18: drawer header edit-device button — captured WITH id + dataset
    // so one control serves both queries (same shape as the group-chips).
    // Must run before the generic id pass: that regex is greedy and would
    // capture the trailing data-subentry-id attribute as the element's id.
    for (const match of value.matchAll(/<button\b[^>]*id="drawer-edit-device"[^>]*>/g)) {
      const attrs = match[0];
      this.controls.push(new FakeControl({
        tagName: "BUTTON",
        className: "pill-btn drawer-edit",
        id: "drawer-edit-device",
        dataset: { subentryId: decode(attrs.match(/data-subentry-id="([^"]*)"/)?.[1]) },
      }));
    }
    // Everything addressed by id (inputs, selects, buttons, drawer parts).
    for (const match of value.matchAll(/<(input|select|button|div|aside)\b[^>]*\bid="([^"]+)"[^>]*>/g)) {
      const [, tag, id] = match;
      if (this.controls.some((control) => control.id === id)) continue;
      const control = new FakeControl({
        tagName: tag.toUpperCase(),
        id,
        value: decode(match[0].match(/\bvalue="([^"]*)"/)?.[1]),
      });
      this.controls.push(control);
    }
  }
  get innerHTML() {
    return this._innerHTML;
  }
  querySelectorAll(selector) {
    // Comma-separated selector lists, class-token and #id matching, and
    // connected-only results (stale controls from older renders drop out —
    // mirroring real DOM semantics after innerHTML replacement).
    const parts = String(selector)
      .split(",")
      .map((part) => part.trim())
      .filter(Boolean);
    const out = [];
    for (const control of this.controls) {
      if (!control.isConnected) continue;
      for (const part of parts) {
        if (part.startsWith("#")) {
          if (control.id === part.slice(1)) {
            out.push(control);
            break;
          }
        } else if (part.startsWith(".")) {
          const classes = String(control.className || "").split(/\s+/);
          if (classes.includes(part.slice(1))) {
            out.push(control);
            break;
          }
        }
      }
    }
    return out;
  }
  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }
}

class FakeHTMLElement {
  constructor() {
    this.listeners = new Map();
  }
  addEventListener(type, listener) {
    const list = this.listeners.get(type) || [];
    list.push(listener);
    this.listeners.set(type, list);
  }
  removeEventListener(type, listener) {
    this.listeners.set(
      type,
      (this.listeners.get(type) || []).filter((item) => item !== listener)
    );
  }
  dispatchEvent(event) {
    const list = this.listeners.get(event && event.type) || [];
    for (const listener of list) {
      listener({ target: this, currentTarget: this, ...event });
    }
    return true;
  }
  attachShadow(options) {
    assert.deepEqual(options, { mode: "open" });
    this.shadowRoot = new FakeShadowRoot();
    return this.shadowRoot;
  }
}

let harness;
function installHarness() {
  if (harness) return harness;
  const storage = new Map();
  const assigned = [];
  global.HTMLElement = FakeHTMLElement;
  global.CustomEvent = class CustomEvent {
    constructor(type, options = {}) {
      this.type = type;
      this.bubbles = !!options.bubbles;
      this.composed = !!options.composed;
      this.detail = options.detail;
    }
  };
  global.document = {
    activeElement: null,
    createElement(tag) {
      const element = new FakeControl({ tagName: tag.toUpperCase() });
      return element;
    },
  };
  global.requestAnimationFrame = (callback) => setTimeout(callback, 0);
  global.cancelAnimationFrame = clearTimeout;
  global.window = {
    customCards: [],
    location: { assign: (url) => assigned.push(url) },
    localStorage: {
      getItem(key) { return storage.get(key) ?? null; },
      setItem(key, value) { storage.set(key, String(value)); },
    },
  };
  global.customElements = {
    registry: new Map(),
    get(name) { return this.registry.get(name); },
    define(name, klass) { this.registry.set(name, klass); },
  };
  global.ResizeObserver = class {
    constructor(callback) {
      this.callback = callback;
      global.lastResizeObserver = this;
    }
    observe(target) { this.target = target; }
    disconnect() { this.disconnected = true; }
  };

  require(path.resolve(__dirname, "../custom_components/uninus_device_monitor_center/www/uninus-device-monitor-center-card.js"));
  harness = {
    Card: customElements.get("uninus-device-monitor-center-card"),
    FakeControl,
    assigned,
    storage,
  };
  return harness;
}

// Importing this helper registers no tests and mutates no browser globals.
module.exports = { installHarness, FakeControl, decode };