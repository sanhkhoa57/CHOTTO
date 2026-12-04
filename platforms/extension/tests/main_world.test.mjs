// @ts-check
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const MAIN_WORLD_SRC = await readFile(path.resolve(HERE, "../src/main_world.js"), "utf-8");

/**
 * Tạo realm trình duyệt giả lập (đủ ``window``, ``HTMLAnchorElement``, ``HTMLAreaElement``,
 * ``HTMLIFrameElement``) để kiểm thử ``src/main_world.js`` không cần trình duyệt thật.
 * @param {{origin?: string, baseURI?: string, parent?: any}} [opts]
 */
function createRealm(opts = {}) {
  const origin = opts.origin ?? "https://chat.zalo.me";
  const baseURI = opts.baseURI ?? `${origin}/`;
  /** @type {string[]} */
  const dispatched = [];
  /** @type {Array<{url: any, target: any, features: any}>} */
  const nativeOpens = [];
  /** @type {any[]} */
  const nativeClicks = [];

  class HTMLElement {
    /** @param {Record<string, string>} [attrs] */
    constructor(attrs = {}) {
      /** @type {Map<string, string>} */
      this._attrs = new Map(Object.entries(attrs));
    }
    /** @param {string} name */
    hasAttribute(name) {
      return this._attrs.has(name);
    }
    /** @param {string} name */
    getAttribute(name) {
      return this._attrs.get(name) ?? null;
    }
    click() {
      nativeClicks.push(this);
      return "native-click";
    }
  }

  class HTMLAnchorElement extends HTMLElement {
    get href() {
      const raw = this.getAttribute("href");
      if (raw === null) return "";
      try {
        return new URL(raw, baseURI).href;
      } catch {
        return raw;
      }
    }
  }

  class HTMLAreaElement extends HTMLAnchorElement {}

  class HTMLIFrameElement {
    /** @param {any} childWin */
    constructor(childWin) {
      this._childWin = childWin;
    }
    get contentWindow() {
      return this._childWin;
    }
    get contentDocument() {
      return this._childWin.document;
    }
  }

  class HTMLFrameElement extends HTMLIFrameElement {}
  class HTMLObjectElement extends HTMLIFrameElement {}

  class FakeCustomEvent {
    /**
     * @param {string} type
     * @param {{detail?: any}} [init]
     */
    constructor(type, init = {}) {
      this.type = type;
      this.detail = init.detail;
    }
  }

  /** @type {any} */
  const win = {
    URL,
    CustomEvent: FakeCustomEvent,
    console,
    location: { protocol: new URL(baseURI).protocol, origin, href: baseURI },
    document: { baseURI },
    HTMLElement,
    HTMLAnchorElement,
    HTMLAreaElement,
    HTMLIFrameElement,
    HTMLFrameElement,
    HTMLObjectElement,
    /**
     * @param {any} url
     * @param {any} target
     * @param {any} features
     */
    open(url, target, features) {
      nativeOpens.push({ url, target, features });
      return "native-open";
    },
    /** @param {FakeCustomEvent} event */
    dispatchEvent(event) {
      if (event.type === "chotto:open") dispatched.push(String(event.detail));
      return true;
    },
  };
  win.window = win;
  win.parent = opts.parent ?? win;
  return { win, dispatched, nativeOpens, nativeClicks };
}

test("main_world: chặn đồng bộ window.open và a.click() cho link ngoài, bỏ qua link nội bộ và tải file", () => {
  const { win, dispatched, nativeOpens, nativeClicks } = createRealm();
  vm.runInNewContext(MAIN_WORLD_SRC, win);

  // window.open link ngoài -> bị chặn đồng bộ
  assert.equal(win.open("https://vietc0mbank.com.vn/otp", "_blank"), null);
  assert.deepEqual(dispatched, ["https://vietc0mbank.com.vn/otp"]);
  assert.equal(nativeOpens.length, 0);

  // window.open cùng origin / trống -> gọi hàm gốc
  assert.equal(win.open("/conversation/123", "_blank"), "native-open");
  assert.equal(win.open("", "_blank"), "native-open");
  assert.equal(nativeOpens.length, 2);

  // a.click() link ngoài -> bị chặn đồng bộ, không gọi nativeClick
  const extAnchor = new win.HTMLAnchorElement({ href: "https://evil-zalo.top/login", target: "_blank" });
  extAnchor.click();
  assert.deepEqual(dispatched, ["https://vietc0mbank.com.vn/otp", "https://evil-zalo.top/login"]);
  assert.equal(nativeClicks.length, 0);

  // area.click() link ngoài -> cũng bị chặn đồng bộ
  const extArea = new win.HTMLAreaElement({ href: "https://phish.example/promo" });
  extArea.click();
  assert.equal(dispatched.at(-1), "https://phish.example/promo");
  assert.equal(nativeClicks.length, 0);

  // a.click() có download, nội bộ, không href, rỗng, mailto -> không bị chặn
  const downloadAnchor = new win.HTMLAnchorElement({ href: "https://dl.zdn.vn/tailieu.pdf", download: "tailieu.pdf" });
  const internalAnchor = new win.HTMLAnchorElement({ href: "/conversation/456" });
  const noHrefAnchor = new win.HTMLAnchorElement({});
  const emptyHrefAnchor = new win.HTMLAnchorElement({ href: "   " });
  const mailtoAnchor = new win.HTMLAnchorElement({ href: "mailto:support@example.com" });
  for (const el of [downloadAnchor, internalAnchor, noHrefAnchor, emptyHrefAnchor, mailtoAnchor]) {
    assert.equal(el.click(), "native-click");
  }
  assert.equal(nativeClicks.length, 5);
  assert.equal(dispatched.length, 3);
});

test("main_world: bọc luôn a.click() và window.open bên trong iframe ẩn cùng origin", () => {
  const parentRealm = createRealm();
  const childRealm = createRealm({ baseURI: "about:blank", parent: parentRealm.win });
  vm.runInNewContext(MAIN_WORLD_SRC, parentRealm.win);

  const iframe = new parentRealm.win.HTMLIFrameElement(childRealm.win);
  // Chạm contentWindow để kích hoạt patchFrames -> patchWindow(child)
  const childWin = iframe.contentWindow;
  assert.equal(childWin.open("https://vietc0mbank.com.vn/from-iframe", "_blank"), null);
  const childAnchor = new childWin.HTMLAnchorElement({ href: "https://vietc0mbank.com.vn/a-from-iframe" });
  childAnchor.click();
  // Đường dẫn tương đối trong iframe about:blank -> giải theo origin của trang cha, không bị chặn nhầm
  assert.equal(childWin.open("/conversation/789", "_blank"), "native-open");
  const childInternalAnchor = new childWin.HTMLAnchorElement({ href: "/conversation/789" });
  assert.equal(childInternalAnchor.click(), "native-click");

  assert.deepEqual(parentRealm.dispatched, [
    "https://vietc0mbank.com.vn/from-iframe",
    "https://vietc0mbank.com.vn/a-from-iframe",
  ]);
  assert.equal(childRealm.nativeOpens.length, 1);
  assert.equal(childRealm.nativeClicks.length, 1);
});
