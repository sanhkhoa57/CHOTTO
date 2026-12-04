// @ts-check
/**
 * Chạy trong "main world" của chat.zalo.me (cùng môi trường với script của Zalo) từ ``document_start``.
 *
 * Bọc đồng bộ các cách JS mở liên kết ra ngoài:
 * - ``window.open`` (kể cả trong iframe ẩn do Zalo tạo như ``iframeOpen``).
 * - ``HTMLAnchorElement.prototype.click`` / ``HTMLAreaElement.prototype.click`` (kể cả thẻ ``<a>`` ẩn
 *   chưa gắn DOM rồi gọi ``.click()``, vốn không nổi bọt lên ``window`` nên ``content.js`` không bắt được).
 *
 * Liên kết http(s) ra ngoài Zalo không được mở trực tiếp mà được chuyển cho content script của CHOTTO qua
 * sự kiện ``chotto:open`` để thẩm định trước. Các lời gọi khác (cùng origin, ``about:blank``, thẻ có thuộc
 * tính ``download``, scheme khác http(s), không tham số) đi thẳng tới hàm gốc; tab trống mở kiểu đó vẫn
 * được lưới an toàn của service worker theo dõi khi nó điều hướng ra ngoài.
 */
(() => {
  const FLAG = "__chottoMainWorldLoaded";
  if (/** @type {any} */ (window)[FLAG]) return;
  Object.defineProperty(window, FLAG, { value: true });

  // Iframe about:blank (như iframe ẩn của iframeOpen) không thấy cú bấm của người dùng: chuyển link lên
  // cửa sổ có trang thật đã tạo ra nó. Lấy ngay lúc document_start, trước khi script của Zalo gán
  // ``window.parent = null``.
  /** @type {Window} */
  let home = window;
  try {
    while (home.location.protocol === "about:" && home.parent !== home) {
      const up = home.parent;
      void up.location.href; // ném SecurityError nếu khác origin
      home = up;
    }
  } catch {
    // Cha khác origin: giữ cửa sổ gần nhất đọc được.
  }
  const ownOrigin = home.location.origin;

  /**
   * ``baseURI`` hợp lệ của ``win`` (tránh ``about:blank`` làm lỗi khi phân tích URL tương đối).
   * @param {any} win
   * @returns {string}
   */
  function baseUriOf(win) {
    const raw = win.document?.baseURI;
    return typeof raw === "string" && raw !== "" && !raw.startsWith("about:") ? raw : home.document.baseURI;
  }

  /**
   * Chuỗi URL http(s) trỏ ra ngoài ``ownOrigin``, hoặc ``null``.
   * @param {unknown} raw
   * @param {string} baseURI
   * @returns {string | null}
   */
  function externalHttpUrl(raw, baseURI) {
    if (raw === undefined || raw === null) return null;
    const text = String(raw).trim();
    if (text === "") return null;
    try {
      const parsed = new URL(text, baseURI);
      if ((parsed.protocol === "http:" || parsed.protocol === "https:") && parsed.origin !== ownOrigin) {
        return parsed.href;
      }
    } catch (error) {
      console.warn("CHOTTO: URL không đọc được, để trình duyệt xử lý", error);
    }
    return null;
  }

  /**
   * Bọc ``open`` và ``HTMLAnchorElement``/``HTMLAreaElement.prototype.click`` của một cửa sổ
   * (chính trang hoặc iframe cùng origin).
   * @param {any} win
   */
  function patchWindow(win) {
    try {
      if (!win || Object.prototype.hasOwnProperty.call(win, "__chottoOpenPatched")) return;
      Object.defineProperty(win, "__chottoOpenPatched", { value: true });
      const nativeOpen = win.open;
      /**
       * @param {string | URL} [url]
       * @param {string} [target]
       * @param {string} [features]
       */
      const chottoOpen = function (url, target, features) {
        const href = externalHttpUrl(url, baseUriOf(win));
        if (href !== null) {
          home.dispatchEvent(new CustomEvent("chotto:open", { detail: href }));
          return null;
        }
        return nativeOpen.call(win, url, target, features);
      };
      Object.defineProperty(chottoOpen, "toString", { value: () => nativeOpen.toString() });
      Object.defineProperty(win, "open", { value: chottoOpen, writable: true, configurable: true, enumerable: true });
      patchAnchors(win);
      patchFrames(win);
    } catch {
      // Cửa sổ khác origin: không đụng được, cũng không cần (script của Zalo không chạy trong đó).
    }
  }

  /**
   * Bọc ``click()`` trên ``HTMLAnchorElement``/``HTMLAreaElement`` trong một realm để chặn đồng bộ
   * các cú mở link bằng ``document.createElement("a"); a.click()`` trước khi trình duyệt kịp mở tab mới.
   * @param {any} win
   */
  function patchAnchors(win) {
    const nativeClick = win.HTMLElement?.prototype?.click;
    if (typeof nativeClick !== "function") return;
    for (const ctor of [win.HTMLAnchorElement, win.HTMLAreaElement]) {
      const proto = ctor?.prototype;
      if (!proto) continue;
      const ownClick = Object.prototype.hasOwnProperty.call(proto, "click") ? proto.click : nativeClick;
      /** @this {any} */
      const chottoClick = function () {
        if (
          this
          && (this instanceof ctor)
          && !this.hasAttribute("download")
          && this.hasAttribute("href")
        ) {
          const raw = this.getAttribute("href");
          if (raw !== null && raw.trim() !== "") {
            const href = externalHttpUrl(this.href || raw, baseUriOf(win));
            if (href !== null) {
              home.dispatchEvent(new CustomEvent("chotto:open", { detail: href }));
              return;
            }
          }
        }
        return ownClick.call(this);
      };
      Object.defineProperty(chottoClick, "toString", { value: () => ownClick.toString() });
      Object.defineProperty(proto, "click", { value: chottoClick, writable: true, configurable: true, enumerable: true });
    }
  }

  /**
   * Bọc getter ``contentWindow``/``contentDocument`` của iframe/frame/object trong một realm.
   * @param {any} win
   */
  function patchFrames(win) {
    for (const ctor of [win.HTMLIFrameElement, win.HTMLFrameElement, win.HTMLObjectElement]) {
      const proto = ctor?.prototype;
      if (!proto) continue;
      const winDesc = Object.getOwnPropertyDescriptor(proto, "contentWindow");
      const docDesc = Object.getOwnPropertyDescriptor(proto, "contentDocument");
      const getWin = winDesc?.get;
      if (!getWin) continue;
      Object.defineProperty(proto, "contentWindow", {
        ...winDesc,
        get() {
          const child = getWin.call(this);
          patchWindow(child);
          return child;
        },
      });
      const getDoc = docDesc?.get;
      if (getDoc) {
        Object.defineProperty(proto, "contentDocument", {
          ...docDesc,
          get() {
            patchWindow(getWin.call(this));
            return getDoc.call(this);
          },
        });
      }
    }
  }

  patchWindow(window);
})();
