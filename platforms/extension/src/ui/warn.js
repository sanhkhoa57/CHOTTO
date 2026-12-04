// @ts-check
/**
 * Trang cảnh báo của lưới an toàn: tab mới mở từ Zalo mà chưa qua kiểm tra được chuyển tới đây.
 * Trang thẩm định liên kết (``?u=``); an toàn thì service worker điều hướng tab tới đích, rủi ro thì hiện
 * "Khoan đã!" như trên Zalo ("Đóng" sẽ đóng tab này).
 */

export {};

const statusLine = /** @type {HTMLElement} */ (document.getElementById("status"));

/**
 * @param {Record<string, unknown>} message
 * @returns {Promise<any>}
 * @throws {Error} Service worker trả lỗi.
 */
async function ask(message) {
  const reply = await chrome.runtime.sendMessage(message);
  if (!reply || reply.ok !== true) throw new Error(reply?.error ?? "Không có phản hồi từ CHOTTO");
  return reply.value;
}

let lang = /^vi\b/i.test(chrome.i18n.getUILanguage()) ? "vi" : "en";
/**
 * @param {string} vi
 * @param {string} en
 */
const t = (vi, en) => (lang === "en" ? en : vi);

/** Thẩm định liên kết trong tham số ``u``. */
async function main() {
  const stored = /** @type {{settings?: {language?: string}}} */ (await chrome.storage.local.get("settings"));
  const language = stored.settings?.language;
  if (language === "vi" || language === "en") lang = language;
  document.documentElement.lang = lang;
  const target = new URLSearchParams(location.search).get("u");
  if (!target) {
    statusLine.textContent = t("Không có liên kết để kiểm tra.", "There is no link to check.");
    return;
  }
  document.title = t("CHOTTO – Đang kiểm tra liên kết", "CHOTTO – Checking link");
  statusLine.textContent = t("Đang kiểm tra liên kết mở từ Zalo…", "Checking a link opened from Zalo…");
  const answer = await ask({ type: "inspect", url: target, disposition: { kind: "current" }, via: "tab-moi" });
  if (answer.action !== "friction") {
    statusLine.textContent = t("Liên kết an toàn, đang mở…", "The link looks safe, opening…");
    return;
  }
  document.title = t("CHOTTO – Khoan đã!", "CHOTTO – Hold on!");
  statusLine.textContent = t("CHOTTO đã dừng liên kết này lại để bạn kiểm tra.", "CHOTTO stopped this link so you can check it.");
  /** @type {any} */ (globalThis).ChottoFriction.show({
    view: answer.view,
    lockMs: answer.lockMs,
    parent: document.body,
    decide: (/** @type {string} */ choice, /** @type {boolean} */ trusted) =>
      ask({ type: "decide", token: answer.token, choice, trusted }),
  });
}

main().catch((error) => {
  console.error("CHOTTO: trang cảnh báo lỗi", error);
  statusLine.textContent = t(`CHOTTO không kiểm tra được liên kết này (${error instanceof Error ? error.message : String(error)}). `
    + "Hãy đóng tab và hỏi lại người gửi.", `CHOTTO couldn't check this link (${error instanceof Error ? error.message : String(error)}). `
    + "Close this tab and ask the sender.");
});
