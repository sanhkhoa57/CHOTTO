// @ts-check
/**
 * Chạy trong "main world" của chat.zalo.me (cùng môi trường với script của Zalo) từ ``document_start``.
 *
 * Bọc ``window.open``: liên kết http(s) ra ngoài Zalo không được mở trực tiếp mà được chuyển cho
 * content script của CHOTTO qua sự kiện ``chotto:open`` để thẩm định trước. Các lời gọi khác (cùng origin,
 * ``about:blank``, không tham số) đi thẳng tới hàm gốc; tab trống mở kiểu đó vẫn được lưới an toàn của
 * service worker theo dõi khi nó điều hướng ra ngoài.
 *
 * Zalo mở link bằng ``iframeOpen``: tạo iframe ẩn, chèn script gọi ``window.open`` CỦA IFRAME (iframe vừa
 * tạo chưa kịp có content script). Nên ``open`` của mọi iframe cùng origin cũng được bọc ngay khi trang
 * chạm tới ``contentWindow``/``contentDocument``; sự kiện luôn bắn lên cửa sổ chứa script này.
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
   * Bọc ``open`` của một cửa sổ (chính trang hoặc iframe cùng origin).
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
        if (url !== undefined && url !== null && String(url) !== "") {
          try {
            const parsed = new URL(String(url), win.document.baseURI);
            if ((parsed.protocol === "http:" || parsed.protocol === "https:") && parsed.origin !== ownOrigin) {
              home.dispatchEvent(new CustomEvent("chotto:open", { detail: parsed.href }));
              return null;
            }
          } catch (error) {
            console.warn("CHOTTO: URL window.open không đọc được, để trình duyệt xử lý", error);
          }
        }
        return nativeOpen.call(win, url, target, features);
      };
      Object.defineProperty(chottoOpen, "toString", { value: () => nativeOpen.toString() });
      Object.defineProperty(win, "open", { value: chottoOpen, writable: true, configurable: true, enumerable: true });
      patchFrames(win);
    } catch {
      // Cửa sổ khác origin: không đụng được, cũng không cần (script của Zalo không chạy trong đó).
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
