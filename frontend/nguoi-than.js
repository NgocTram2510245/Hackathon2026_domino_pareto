/* Sổ tin cậy — TrustGate AI.
 * Đọc mã QR ngay trên máy (jsQR, cùng bộ đọc với Extension), kiểm VietQR + CRC theo luật của
 * backend/vietqr_parser.py, rồi so tài khoản nhận với tài khoản người thân đã xác minh lưu trong
 * trình duyệt (localStorage). Ảnh, tin nhắn và sổ tin cậy không được gửi lên máy chủ.
 * Luật kết luận: khớp tài khoản đã lưu -> XANH; khác tài khoản đã lưu -> ĐỎ; chưa lưu gì -> VÀNG.
 * Từ khóa trong tin nhắn chỉ để tham khảo, không quyết định kết quả. */
(() => {
  "use strict";

  const STORE_KEY = "trustgate.trustbook.v1";
  const MODE_KEY = "trustgate.trustbook.mode";
  const OTHER = "__other__";
  const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
  const BANKS = [
    ["000000", "Ngân hàng DEMO (mô phỏng)"],
    ["970436", "Vietcombank"], ["970418", "BIDV"], ["970415", "VietinBank"], ["970405", "Agribank"],
    ["970422", "MB"], ["970407", "Techcombank"], ["970416", "ACB"], ["970432", "VPBank"],
    ["970423", "TPBank"], ["970403", "Sacombank"], ["970448", "OCB"],
  ];
  const BANK_NAME = new Map(BANKS);
  // Synthetic sample: bank 000000, 000DEMO... accounts and 000... phone numbers are not real.
  const SAMPLE_BOOK = { contacts: [
    { id: "me", name: "Mẹ", phone: "0000000001",
      accounts: [{ bin: "000000", account: "000DEMOME", savedAt: "2026-11-02" }] },
    { id: "lan", name: "Chị Lan", phone: "0000000002", accounts: [] },
  ] };
  const DEMOS = {
    ok: { sender: "me", image: "/demo/assets/relative/qr-me.png",
      message: "Con ơi, chuyển giúp mẹ 5 triệu đóng tiền điện nhé. Mẹ gửi mã QR đây." },
    hacked: { sender: "me", image: "/demo/assets/relative/qr-la.png",
      message: "Mẹ đang kẹt việc gấp, con chuyển giúp mẹ 5 triệu vào tài khoản của bạn mẹ nhé, mai mẹ trả. "
        + "Mẹ đang họp không nghe máy được, đừng nói với bố." },
    unknown: { sender: "lan", image: "/demo/assets/relative/qr-la.png",
      message: "Lan đây, em ơi chuyển gấp cho chị 5 triệu, chị đang ở bệnh viện, mai chị gửi lại nhé." },
  };
  // Keyword cues seen in hijacked-account messages. "exact" phrases keep Vietnamese diacritics;
  // "loose" phrases also match text typed without diacritics. "*" allows one word in between.
  const CUES = [
    { id: "URGENT", label: "Giục chuyển gấp", exact: ["gấp", "khẩn"],
      loose: ["chuyen gap", "viec gap", "ngay bay gio", "khan cap", "nhanh len", "nhanh giup"] },
    { id: "THIRD_PARTY", label: "Nhờ chuyển vào tài khoản của người khác", exact: [],
      loose: ["tai khoan cua ban", "tai khoan ban", "tk cua ban", "stk cua ban", "tai khoan nguoi quen",
        "tai khoan doi tac", "tai khoan cong ty", "chuyen ho"] },
    { id: "BORROW", label: "Hỏi mượn tiền, hứa trả lại", exact: ["mượn"],
      loose: ["muon tam", "mai * tra", "toi * tra", "tra lai", "gui lai", "chuyen lai", "ung truoc"] },
    { id: "NO_CALL", label: "Tránh nghe máy hoặc gọi video", exact: ["đang bận", "đừng gọi"],
      loose: ["dang hop", "khong nghe may", "khong nghe duoc", "khong goi duoc", "khong tien nghe",
        "hong mic", "mang yeu", "nhan tin thoi"] },
    { id: "SECRET", label: "Dặn giữ bí mật", exact: [], loose: ["dung noi", "dung bao", "giu bi mat", "dung ke"] },
    { id: "EMERGENCY", label: "Kể chuyện khẩn cấp", exact: [],
      loose: ["benh vien", "tai nan", "cap cuu", "cong an", "bi bat", "nop phat"] },
    { id: "BANK_ISSUE", label: "Nói tài khoản hoặc app ngân hàng của mình bị lỗi", exact: [],
      loose: ["bi khoa", "bi loi", "loi app", "app loi", "khong chuyen duoc", "het han muc"] },
  ];
  const STATUS_LABEL = { RED: "MÂU THUẪN — DỪNG LẠI", YELLOW: "CHƯA ĐỦ BẰNG CHỨNG", GREEN: "KHỚP SỔ TIN CẬY" };
  const ICON = { RED: "!", YELLOW: "?", GREEN: "✓" };

  const $ = (selector) => document.querySelector(selector);
  const state = { image: null, previewUrl: null, busy: false };

  /* ---------- Small helpers ---------- */
  function h(tag, attrs = {}, ...children) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") el.className = value;
      else if (key === "text") el.textContent = value;
      else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
      else el.setAttribute(key, value === true ? "" : value);
    }
    for (const child of children.flat(Infinity)) {
      if (child !== null && child !== undefined && child !== false) el.append(child);
    }
    return el;
  }
  const bankName = (bin) => (bin ? BANK_NAME.get(bin) || `Ngân hàng mã ${bin}` : "Chưa rõ ngân hàng");
  const normAccount = (value) => String(value || "").replace(/[\s.\-]/g, "").toUpperCase();
  const normPhone = (value) => String(value || "").replace(/[^\d+]/g, "");
  const money = (amount) => `${Number(amount).toLocaleString("vi-VN")} đ`;
  const showDate = (iso) => (/^\d{4}-\d{2}-\d{2}$/.test(iso || "") ? iso.split("-").reverse().join("/") : "không rõ ngày");
  function today() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }
  const newId = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`);

  /* ---------- Trusted book (localStorage, this device only) ---------- */
  let memoryBook = null;
  function loadBook() {
    try {
      const data = JSON.parse(localStorage.getItem(STORE_KEY) || "null");
      if (data && Array.isArray(data.contacts)) return sanitizeBook(data);
    } catch { /* storage unavailable or damaged: fall back to memory */ }
    return memoryBook || { contacts: [] };
  }
  function sanitizeBook(data) {
    return { contacts: data.contacts.filter((c) => c && typeof c.name === "string").map((c) => ({
      id: String(c.id || newId()), name: c.name.slice(0, 40), phone: normPhone(c.phone).slice(0, 15),
      accounts: (Array.isArray(c.accounts) ? c.accounts : []).filter((a) => a && a.account).map((a) => ({
        bin: /^\d{6}$/.test(a.bin || "") ? a.bin : null, account: normAccount(a.account).slice(0, 19),
        savedAt: /^\d{4}-\d{2}-\d{2}$/.test(a.savedAt || "") ? a.savedAt : null,
      })),
    })) };
  }
  function saveBook(book) {
    memoryBook = book;
    try { localStorage.setItem(STORE_KEY, JSON.stringify(book)); } catch { /* keep in memory */ }
    renderBook();
  }
  function resetSampleContacts() {
    // Demo runs stay repeatable: sample contacts go back to their sample state, others are kept.
    const book = loadBook();
    for (const sample of SAMPLE_BOOK.contacts) {
      const copy = JSON.parse(JSON.stringify(sample));
      const index = book.contacts.findIndex((c) => c.id === sample.id);
      if (index >= 0) book.contacts[index] = copy;
      else book.contacts.push(copy);
    }
    saveBook(book);
  }

  /* ---------- Message cues (keyword matching, not AI) ---------- */
  const MARKS = /[̀-ͯ]/g;
  function normalizeText(text) {
    // One output character per UTF-16 unit, so match positions map back to the original text.
    const source = String(text || "").normalize("NFC");
    let plain = "";
    let folded = "";
    for (let i = 0; i < source.length; i++) {
      const lower = source[i].toLowerCase();
      const one = lower.length === 1 ? lower : " ";
      const isWord = /[\p{L}\p{N}]/u.test(one);
      const base = one === "đ" ? "d" : one.normalize("NFD").replace(MARKS, "");
      plain += isWord ? one : " ";
      folded += isWord && /^[a-z0-9]$/.test(base) ? base : " ";
    }
    return { source, plain, folded };
  }
  const escapeRe = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  function phraseRegex(phrase, key) {
    const words = phrase.trim().split(/\s+/).map((w) => (w === "*" ? "*" : normalizeText(w)[key].trim()));
    let src = "";
    words.forEach((word, i) => {
      if (word === "*") src += "(?:[^ ]+ +)?";
      else src += escapeRe(word) + (i < words.length - 1 ? " +" : "");
    });
    return new RegExp(`(?:^| )(${src})(?= |$)`, "g");
  }
  const CUE_RULES = CUES.map((cue) => ({
    ...cue,
    rules: [...cue.exact.map((p) => ({ key: "plain", re: phraseRegex(p, "plain") })),
      ...cue.loose.map((p) => ({ key: "folded", re: phraseRegex(p, "folded") }))],
  }));
  function findCues(text) {
    const norm = normalizeText(text);
    const hits = [];
    for (const cue of CUE_RULES) {
      const ranges = [];
      for (const { key, re } of cue.rules) {
        re.lastIndex = 0;
        let m;
        while ((m = re.exec(norm[key]))) {
          const start = m.index + m[0].length - m[1].length;
          ranges.push([start, start + m[1].length]);
        }
      }
      ranges.sort((a, b) => (b[1] - b[0]) - (a[1] - a[0]));
      const kept = [];
      for (const r of ranges) if (!kept.some((k) => r[0] < k[1] && k[0] < r[1])) kept.push(r);
      kept.sort((a, b) => a[0] - b[0]);
      if (kept.length) hits.push({ id: cue.id, label: cue.label, quotes: kept.map(([s, e]) => norm.source.slice(s, e)) });
    }
    return hits;
  }

  /* ---------- VietQR (same rules as backend/vietqr_parser.py) ---------- */
  function parseTlv(text) {
    const fields = new Map();
    let pos = 0;
    while (pos < text.length) {
      const header = text.slice(pos, pos + 4);
      if (!/^[0-9]{4}$/.test(header)) throw new Error("INVALID_TLV");
      const tag = header.slice(0, 2);
      const size = Number(header.slice(2));
      pos += 4;
      if (!size || pos + size > text.length || fields.has(tag)) throw new Error("INVALID_TLV");
      fields.set(tag, text.slice(pos, pos + size));
      pos += size;
    }
    return fields;
  }
  function crc16(text) { // CRC-16/CCITT-FALSE, equal to Python binascii.crc_hqx(data, 0xFFFF)
    let crc = 0xffff;
    for (const byte of new TextEncoder().encode(text)) {
      crc ^= byte << 8;
      for (let bit = 0; bit < 8; bit++) crc = crc & 0x8000 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff;
    }
    return crc;
  }
  function parseVietQR(payload) {
    let crcValid = null;
    try {
      if (typeof payload !== "string" || payload.length < 8 || payload.length > 4096) throw new Error("INVALID_LENGTH");
      const fields = parseTlv(payload);
      const tags = [...fields.keys()];
      if (tags[tags.length - 1] !== "63" || !/^[0-9A-Fa-f]{4}$/.test(fields.get("63"))) throw new Error("INVALID_CRC_FIELD");
      crcValid = crc16(payload.slice(0, -4)) === parseInt(fields.get("63"), 16);
      if (!crcValid) throw new Error("INVALID_CRC");
      if (tags[0] !== "00" || fields.get("00") !== "01") throw new Error("UNSUPPORTED_VERSION");
      if (!["11", "12"].includes(fields.get("01"))) throw new Error("UNSUPPORTED_INITIATION");
      if (fields.get("53") !== "704" || fields.get("58") !== "VN") throw new Error("UNSUPPORTED_CURRENCY_OR_COUNTRY");
      if (tags.some((t) => ["55", "56", "57"].includes(t))) throw new Error("UNSUPPORTED_FEE");
      if (tags.some((t) => t >= "02" && t <= "51" && t !== "38")) throw new Error("MULTIPLE_OR_UNSUPPORTED_NETWORKS");
      const merchant = parseTlv(fields.get("38") || "");
      if (merchant.get("00") !== "A000000727" || merchant.get("02") !== "QRIBFTTA") throw new Error("UNSUPPORTED_SERVICE");
      const beneficiary = parseTlv(merchant.get("01") || "");
      const bin = beneficiary.get("00") || "";
      const account = beneficiary.get("01") || "";
      if (!/^[0-9]{6}$/.test(bin) || !/^[A-Za-z0-9]{1,19}$/.test(account)) throw new Error("UNSUPPORTED_BENEFICIARY");
      let amount = null;
      if (fields.has("54")) {
        const value = fields.get("54");
        if (value.length > 13 || !/^[0-9]+(?:\.0{1,2})?$/.test(value)) throw new Error("INVALID_VND_AMOUNT");
        amount = Number(value.split(".")[0]);
        if (!amount) throw new Error("INVALID_VND_AMOUNT");
      }
      const extra = parseTlv(fields.get("62") || "");
      if (["01", "05", "08"].some((k) => (extra.get(k) || "").length > 25)) throw new Error("INVALID_ADDITIONAL_FIELD");
      const note = extra.get("08");
      return { ok: true, bin, account, amount, note: note && note !== "***" ? note : null,
        crcValid: true, dynamic: fields.get("01") === "12" };
    } catch (error) {
      return { ok: false, reason: error.message, crcValid };
    }
  }

  /* ---------- QR image decoding on this device ---------- */
  if (typeof OffscreenCanvas === "undefined") {
    // Older Safari: the shared decoder only needs a resizable 2D canvas.
    window.OffscreenCanvas = function OffscreenCanvasShim(width, height) {
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      return canvas;
    };
  }
  function loadBitmap(blob) {
    if (window.createImageBitmap) return createImageBitmap(blob);
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = reject;
      img.src = URL.createObjectURL(blob);
    });
  }
  async function decodeImage(blob) {
    let bitmap;
    try {
      bitmap = await loadBitmap(blob);
    } catch {
      throw new Error("Không mở được ảnh này. Hãy dùng ảnh PNG hoặc JPG.");
    }
    try {
      const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
      let source = bitmap;
      let width = bitmap.width;
      let height = bitmap.height;
      if (scale < 1) {
        width = Math.round(width * scale);
        height = Math.round(height * scale);
        source = document.createElement("canvas");
        source.width = width;
        source.height = height;
        source.getContext("2d").drawImage(bitmap, 0, 0, width, height);
      }
      const result = await window.trustGateQrDecoder.scan(source, width, height, performance.now() + 4000, true);
      if (result.codes.length > 1) throw new Error("Ảnh có từ 2 mã QR trở lên. Hãy cắt ảnh để chỉ còn mã cần chuyển tiền.");
      if (!result.codes.length) {
        throw new Error(result.suspected
          ? "Thấy hình giống mã QR nhưng chưa đọc được. Hãy cắt sát mã QR hoặc chụp rõ hơn."
          : "Không tìm thấy mã QR trong ảnh. Hãy cắt sát mã QR hoặc chụp rõ hơn.");
      }
      if (!result.codes[0].raw) throw new Error("Mã QR dùng định dạng chưa đọc được nội dung.");
      return result.codes[0].raw;
    } finally {
      if (bitmap && bitmap.close) bitmap.close();
    }
  }
  function destinationFromQr(raw) {
    const parsed = parseVietQR(raw);
    if (parsed.ok) return { kind: "ACCOUNT", source: "QR", ...parsed };
    const text = raw.trim();
    if (/^https?:\/\//i.test(text)) return { kind: "URL", source: "QR", url: text.slice(0, 160) };
    if (parsed.reason === "INVALID_CRC") return { kind: "BAD_CRC", source: "QR" };
    return { kind: text.startsWith("0002") ? "UNSUPPORTED" : "NOT_PAYMENT", source: "QR", reason: parsed.reason };
  }

  /* ---------- Decision ---------- */
  function owningContacts(book, dest) {
    return book.contacts.filter((c) => c.accounts.some((a) => normAccount(a.account) === normAccount(dest.account)
      && (!a.bin || !dest.bin || a.bin === dest.bin)));
  }
  function decide({ book, contact, dest, cues }) {
    const name = contact ? contact.name : "người này";
    const base = { contact, dest, cues, compareWith: null, canSave: false };
    if (!dest) {
      return { ...base, status: "YELLOW", title: "Chưa có tài khoản để đối chiếu",
        summary: "Bạn chưa chọn ảnh mã QR hoặc nhập số tài khoản, nên TrustGate chưa so được với sổ tin cậy.",
        advice: `Gọi lại ${name} bằng số đã lưu trước khi chuyển.` };
    }
    if (dest.kind !== "ACCOUNT") {
      const text = {
        URL: ["Mã QR này là một đường link, không phải tài khoản ngân hàng",
          "Đừng mở link, đừng nhập mật khẩu hay mã OTP. Người thân cần tiền thật sẽ gửi số tài khoản."],
        BAD_CRC: ["Mã QR bị hỏng hoặc đã bị chỉnh sửa",
          "Mã kiểm tra (CRC) không khớp với nội dung, nên không tin được số tài khoản bên trong."],
        UNSUPPORTED: ["Không đọc được tài khoản nhận từ mã QR này",
          "Đây là mã thanh toán dạng khác (không phải chuyển khoản VietQR tới tài khoản), trang này chưa so được."],
        NOT_PAYMENT: ["Mã QR này không chứa tài khoản ngân hàng",
          "Nội dung mã QR không phải yêu cầu chuyển khoản."],
      }[dest.kind];
      return { ...base, status: "YELLOW", title: text[0], summary: text[1],
        advice: `Gọi lại ${name} bằng số đã lưu và hỏi lại số tài khoản trong cuộc gọi.` };
    }
    const owners = owningContacts(book, dest).filter((c) => !contact || c.id !== contact.id);
    const ownerNote = owners.length ? ` Tài khoản này đang được lưu cho ${owners.map((c) => c.name).join(", ")}.` : "";
    if (!contact) {
      return { ...base, status: "YELLOW", title: "Người này chưa có trong sổ tin cậy",
        summary: `Chưa có tài khoản đã xác minh nào để so.${ownerNote}`,
        advice: "Gọi lại bằng số điện thoại bạn biết từ trước (không dùng số trong tin nhắn), xác minh xong mới chuyển." };
    }
    if (!contact.accounts.length) {
      return { ...base, status: "YELLOW", canSave: true, title: `Bạn chưa lưu tài khoản nào của ${name}`,
        summary: `Chưa đủ bằng chứng để nói tài khoản này đúng hay sai.${ownerNote}`,
        advice: `Gọi lại ${name} bằng số đã lưu, hỏi một chuyện chỉ người nhà biết. Xác minh xong mới chuyển, rồi lưu tài khoản vào sổ.` };
    }
    const match = contact.accounts.find((a) => normAccount(a.account) === normAccount(dest.account)
      && (!a.bin || !dest.bin || a.bin === dest.bin));
    if (match) {
      const partial = !match.bin || !dest.bin ? " (chỉ so được số tài khoản, hãy xem đúng ngân hàng)" : "";
      return { ...base, status: "GREEN", compareWith: match, title: `Khớp tài khoản đã lưu của ${name}`,
        summary: `Tiền sẽ vào đúng tài khoản bạn đã xác minh ngày ${showDate(match.savedAt)}${partial}.`,
        note: "Trước khi bấm chuyển, vẫn xem tên người nhận hiện trong app ngân hàng." };
    }
    const sameNumber = contact.accounts.find((a) => normAccount(a.account) === normAccount(dest.account));
    if (sameNumber) {
      return { ...base, status: "RED", compareWith: sameNumber, title: "Cùng số tài khoản nhưng khác ngân hàng",
        summary: `Bạn đã lưu số này ở ${bankName(sameNumber.bin)}, còn mã QR chuyển tới ${bankName(dest.bin)}.`,
        advice: `Đừng chuyển. Gọi lại ${name} bằng số đã lưu để hỏi lại.` };
    }
    return { ...base, status: "RED", compareWith: contact.accounts[0],
      title: `Đây không phải tài khoản bạn đã lưu cho ${name}`,
      summary: `Mã QR chuyển tiền tới ${bankName(dest.bin)} · ${dest.account}, không trùng tài khoản nào bạn đã xác minh cho ${name}.${ownerNote}`,
      advice: `Đừng chuyển. Gọi lại ${name} bằng số đã lưu, không gọi số trong tin nhắn. Nick Zalo, Facebook có thể đã bị chiếm.` };
  }

  /* ---------- Rendering ---------- */
  function callAction(contact, primary) {
    const phone = contact && normPhone(contact.phone);
    if (!phone) {
      return h("p", { class: "verdict-note", text: contact
        ? `Gọi lại ${contact.name} bằng số trong danh bạ của bạn (không dùng số trong tin nhắn).`
        : "Gọi lại bằng số bạn biết từ trước, không dùng số trong tin nhắn." });
    }
    return h("a", { class: `btn ${primary ? "btn-danger" : "btn-primary"} call-btn`, href: `tel:${phone}`,
      text: `📞 Gọi lại ${contact.name} · ${phone}` });
  }
  function cueBlock(cues, status) {
    if (!cues.length) return null;
    const total = cues.length;
    const tail = status === "GREEN" ? ", nhưng tiền vẫn vào tài khoản đã xác minh" : "";
    return h("div", {},
      h("p", { class: "verdict-note simple-only",
        text: `Tin nhắn có ${total} dấu hiệu thường gặp khi nick bị chiếm${tail}. Bật "Chi tiết" để xem.` }),
      h("ul", { class: "signals detail-only" }, cues.map((cue) => h("li", { class: "signal" },
        h("b", { text: `${cue.label}: ` }),
        cue.quotes.map((q, i) => [i ? ", " : "", h("q", { text: q })])))));
  }
  function compareTable(v) {
    if (!v.compareWith || !v.dest || v.dest.kind !== "ACCOUNT") return null;
    const saved = v.compareWith;
    const rows = [
      ["Ngân hàng", bankName(v.dest.bin), bankName(saved.bin), !saved.bin || !v.dest.bin || saved.bin === v.dest.bin],
      ["Số tài khoản", v.dest.account, saved.account, normAccount(saved.account) === normAccount(v.dest.account)],
    ];
    return h("div", { class: "table-wrap" }, h("table", { class: "compare" },
      h("thead", {}, h("tr", {}, h("th", { text: "" }), h("th", { text: v.dest.source === "QR" ? "Trong mã QR" : "Trong tin nhắn" }),
        h("th", { text: `Đã lưu cho ${v.contact.name}` }))),
      h("tbody", {}, rows.map(([label, got, want, same]) => h("tr", {},
        h("th", { text: label }),
        h("td", { class: same ? "cell-PASS" : "cell-MISMATCH", text: got }),
        h("td", { text: want }))))));
  }
  function evidenceItem(id, source, lines) {
    return h("div", { class: "evidence" },
      h("div", { class: "evidence-head" }, h("span", { class: "evidence-id", text: id }),
        h("span", { class: "evidence-source", text: source })),
      lines.filter(Boolean).map((line) => h("div", { class: "evidence-note", text: line })));
  }
  function evidenceBox(v) {
    const items = [];
    const d = v.dest;
    if (d && d.kind === "ACCOUNT" && d.source === "QR") {
      items.push(evidenceItem("QR_01", "Mã QR · đọc trên máy", [
        `${bankName(d.bin)} · mã ${d.bin}`, `Tài khoản nhận: ${d.account}`,
        d.amount ? `Số tiền: ${money(d.amount)}` : "Số tiền: người chuyển tự nhập",
        d.note ? `Nội dung: ${d.note}` : null,
        `Mã kiểm tra CRC: hợp lệ · ${d.dynamic ? "QR động (mỗi lần một mã)" : "QR tĩnh"}`]));
    } else if (d && d.kind === "ACCOUNT") {
      items.push(evidenceItem("TXT_01", "Số tài khoản bạn nhập", [`Tài khoản nhận: ${d.account}`, "Không có ngân hàng để so"]));
    } else if (d) {
      items.push(evidenceItem("QR_01", "Mã QR · đọc trên máy", [d.url ? `Đường link: ${d.url}` : `Loại mã: ${d.kind}`]));
    }
    if (v.contact) {
      v.contact.accounts.forEach((a, i) => items.push(evidenceItem(`SO_${String(i + 1).padStart(2, "0")}`,
        `Sổ tin cậy · ${v.contact.name}`, [`${bankName(a.bin)} · ${a.account}`, `Đã xác minh ngày ${showDate(a.savedAt)}`])));
      if (!v.contact.accounts.length) items.push(evidenceItem("SO_00", `Sổ tin cậy · ${v.contact.name}`, ["Chưa lưu tài khoản nào"]));
    }
    v.cues.forEach((cue, i) => items.push(evidenceItem(`MSG_${String(i + 1).padStart(2, "0")}`,
      "Tin nhắn · dò từ khóa", [cue.label, cue.quotes.map((q) => `“${q}”`).join(", ")])));
    return h("div", { class: "evidence-box detail-only" },
      h("div", { class: "section-title", text: "Bằng chứng" }),
      compareTable(v),
      h("div", { class: "evidence-list" }, items),
      h("p", { class: "verdict-note", text: "Luật: khớp tài khoản đã lưu → XANH; khác tài khoản đã lưu → ĐỎ; chưa lưu → VÀNG. "
        + "Từ khóa trong tin nhắn chỉ để tham khảo (dò từ khóa, không phải AI), không quyết định kết quả." }));
  }
  function renderVerdict(v) {
    const card = h("div", { class: `card verdict verdict-${v.status}${v.status === "GREEN" ? " verdict-compact" : ""}` },
      h("div", { class: "verdict-head" },
        h("div", { class: "verdict-icon", "aria-hidden": "true", text: ICON[v.status] }),
        h("div", {}, h("div", { class: "verdict-status", text: STATUS_LABEL[v.status] }),
          h("h3", { class: "verdict-title", text: v.title }))),
      h("p", { class: "verdict-summary", text: v.summary }),
      v.note ? h("p", { class: "verdict-note", text: v.note }) : null,
      cueBlock(v.cues, v.status),
      v.advice ? h("div", { class: "verdict-advice", text: v.advice }) : null);
    if (v.status !== "GREEN") {
      const actions = h("div", { class: "verdict-actions" }, callAction(v.contact, v.status === "RED"));
      if (v.canSave) {
        actions.append(h("button", { type: "button", class: "btn btn-ghost", text: `Tôi đã gọi xác minh — lưu tài khoản này cho ${v.contact.name}`,
          onclick: (event) => saveVerified(v, event.currentTarget) }));
      }
      card.append(actions);
    }
    card.append(evidenceBox(v));
    $("#result").replaceChildren(card);
    if (v.status === "RED") openAlarm(v);
    else $("#result-title").scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function openAlarm(v) {
    const dialog = $("#alarm");
    $("#alarm-title").textContent = v.title;
    $("#alarm-text").textContent = v.advice;
    $("#alarm-call").replaceChildren(callAction(v.contact, true));
    if (dialog.showModal) dialog.showModal();
    else $("#result-title").scrollIntoView({ block: "start" });
  }
  function saveVerified(v, button) {
    const book = loadBook();
    const contact = book.contacts.find((c) => c.id === v.contact.id);
    if (!contact) return;
    if (!contact.accounts.some((a) => normAccount(a.account) === normAccount(v.dest.account) && a.bin === (v.dest.bin || null))) {
      contact.accounts.push({ bin: v.dest.bin || null, account: normAccount(v.dest.account), savedAt: today() });
      saveBook(book);
    }
    button.disabled = true;
    button.textContent = `Đã lưu vào sổ tin cậy của ${contact.name}`;
  }
  function showError(message) {
    $("#result").replaceChildren(h("div", { class: "card error-card" },
      h("h3", { text: "Chưa kiểm tra được" }), h("p", { text: message })));
    $("#result-title").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /* ---------- Check flow ---------- */
  async function runCheck() {
    if (state.busy) return;
    const book = loadBook();
    const senderId = $("#sender").value;
    const contact = book.contacts.find((c) => c.id === senderId) || null;
    const message = $("#message").value;
    const typed = normAccount($("#typed-account").value);
    if (!state.image && !typed && !message.trim()) {
      showFormError("Hãy chọn ảnh mã QR, nhập số tài khoản hoặc dán tin nhắn.");
      return;
    }
    if (!state.image && typed && !/^[A-Z0-9]{1,19}$/.test(typed)) {
      showFormError("Số tài khoản chỉ gồm chữ và số, tối đa 19 ký tự.");
      return;
    }
    showFormError("");
    setBusy(true);
    try {
      let dest = null;
      if (state.image) dest = destinationFromQr(await decodeImage(state.image.blob));
      else if (typed) dest = { kind: "ACCOUNT", source: "TEXT", bin: null, account: typed };
      renderVerdict(decide({ book, contact, dest, cues: findCues(message) }));
    } catch (error) {
      showError(error.message || "Có lỗi khi đọc ảnh.");
    } finally {
      setBusy(false);
    }
  }
  function setBusy(busy) {
    state.busy = busy;
    const button = $("#check-submit");
    button.disabled = busy;
    button.textContent = busy ? "Đang đọc mã QR…" : "Kiểm tra";
    if (busy) {
      $("#result").replaceChildren(h("div", { class: "card loading-row" }, h("div", { class: "spinner" }),
        h("span", { text: "Đang đọc mã QR ngay trên máy…" })));
    }
  }
  function showFormError(message) {
    const el = $("#form-error");
    el.textContent = message;
    el.hidden = !message;
  }
  function setImage(blob, name) {
    if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
    state.image = null;
    state.previewUrl = null;
    $("#qr-preview").hidden = true;
    $("#dropzone").hidden = false;
    if (!blob) return;
    if (!String(blob.type).startsWith("image/")) { showFormError("Hãy chọn một tệp ảnh."); return; }
    if (blob.size > MAX_IMAGE_BYTES) { showFormError("Ảnh lớn hơn 10 MB. Hãy cắt hoặc chụp màn hình phần mã QR."); return; }
    showFormError("");
    state.image = { blob, name };
    state.previewUrl = URL.createObjectURL(blob);
    $("#qr-image").src = state.previewUrl;
    $("#qr-name").textContent = name || "Ảnh đã dán";
    $("#qr-preview").hidden = false;
    $("#dropzone").hidden = true;
  }
  async function runDemo(key) {
    const demo = DEMOS[key];
    if (!demo) return;
    document.querySelectorAll("[data-demo]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.demo === key)));
    resetSampleContacts();
    renderSenders(demo.sender);
    $("#message").value = demo.message;
    $("#typed-account").value = "";
    try {
      const response = await fetch(demo.image, { cache: "no-store" });
      if (!response.ok) throw new Error();
      setImage(await response.blob(), demo.image.split("/").pop());
    } catch {
      showError("Không tải được ảnh QR mẫu. Hãy mở trang qua run_demo.bat (http://127.0.0.1:8000).");
      return;
    }
    await runCheck();
  }

  /* ---------- Book UI ---------- */
  function renderSenders(selected) {
    const select = $("#sender");
    const keep = selected || select.value;
    const book = loadBook();
    select.replaceChildren(...book.contacts.map((c) => h("option", { value: c.id, text: c.name })),
      h("option", { value: OTHER, text: "Người khác (chưa có trong sổ)" }));
    select.value = [...select.options].some((o) => o.value === keep) ? keep : (book.contacts[0] ? book.contacts[0].id : OTHER);
  }
  function renderBook() {
    const book = loadBook();
    const list = $("#book");
    if (!book.contacts.length) {
      list.replaceChildren(h("li", { class: "book-empty", text: "Sổ đang trống. Bấm “Nạp dữ liệu mẫu” hoặc thêm người thân bên dưới." }));
    } else {
      list.replaceChildren(...book.contacts.map((c) => h("li", { class: "contact" },
        h("div", { class: "contact-head" },
          h("span", { class: "contact-name", text: c.name }, c.phone ? h("span", { class: "contact-phone", text: c.phone }) : null),
          h("button", { type: "button", class: "icon-btn", "aria-label": `Xóa ${c.name} khỏi sổ`, text: "×",
            onclick: () => removeContact(c.id) })),
        c.accounts.length ? c.accounts.map((a, i) => h("div", { class: "acct" },
          h("span", {}, `${bankName(a.bin)} · `, h("code", { text: a.account })),
          h("span", { class: "acct-date" }, `xác minh ${showDate(a.savedAt)} `,
            h("button", { type: "button", class: "icon-btn", "aria-label": `Xóa tài khoản ${a.account}`, text: "×",
              onclick: () => removeAccount(c.id, i) }))))
          : h("div", { class: "acct-empty", text: "Chưa lưu tài khoản nào" }))));
    }
    renderSenders();
  }
  function removeContact(id) {
    const book = loadBook();
    book.contacts = book.contacts.filter((c) => c.id !== id);
    saveBook(book);
  }
  function removeAccount(id, index) {
    const book = loadBook();
    const contact = book.contacts.find((c) => c.id === id);
    if (contact) contact.accounts.splice(index, 1);
    saveBook(book);
  }
  function addFromForm(event) {
    event.preventDefault();
    const name = $("#add-name").value.trim().replace(/\s+/g, " ");
    const phone = normPhone($("#add-phone").value);
    const bin = $("#add-bank").value || null;
    const account = normAccount($("#add-account").value);
    const error = !name ? "Hãy nhập tên gọi."
      : phone && !/^\+?\d{8,14}$/.test(phone) ? "Số điện thoại chưa đúng."
        : account && !/^[A-Z0-9]{1,19}$/.test(account) ? "Số tài khoản chỉ gồm chữ và số, tối đa 19 ký tự." : "";
    const errorEl = $("#add-error");
    errorEl.textContent = error;
    errorEl.hidden = !error;
    if (error) return;
    const book = loadBook();
    let contact = book.contacts.find((c) => c.name.toLowerCase() === name.toLowerCase());
    if (!contact) {
      contact = { id: newId(), name: name.slice(0, 40), phone: "", accounts: [] };
      book.contacts.push(contact);
    }
    if (phone) contact.phone = phone;
    if (account && !contact.accounts.some((a) => normAccount(a.account) === account && a.bin === bin)) {
      contact.accounts.push({ bin, account, savedAt: today() });
    }
    saveBook(book);
    $("#add-form").reset();
    renderSenders(contact.id);
  }

  /* ---------- Display mode (Đơn giản / Chi tiết) ---------- */
  function setMode(mode) {
    document.body.dataset.mode = mode;
    document.querySelectorAll("[data-mode]").forEach((b) => {
      if (b.tagName === "BUTTON") b.setAttribute("aria-pressed", String(b.dataset.mode === mode));
    });
    try { localStorage.setItem(MODE_KEY, mode); } catch { /* ignore */ }
  }

  /* ---------- Wiring ---------- */
  function init() {
    $("#add-bank").replaceChildren(...BANKS.map(([bin, label]) => h("option", { value: bin, text: `${label}` })),
      h("option", { value: "", text: "Ngân hàng khác / không rõ" }));
    let mode = "simple";
    try { mode = localStorage.getItem(MODE_KEY) === "detail" ? "detail" : "simple"; } catch { /* ignore */ }
    setMode(mode);
    renderBook();

    $("#check-form").addEventListener("submit", (event) => { event.preventDefault(); runCheck(); });
    $("#qr-file").addEventListener("change", (event) => {
      const file = event.target.files[0];
      setImage(file || null, file && file.name);
      event.target.value = "";
    });
    $("#qr-remove").addEventListener("click", () => setImage(null));
    const zone = $("#dropzone");
    zone.addEventListener("dragover", (event) => { event.preventDefault(); zone.classList.add("dragover"); });
    zone.addEventListener("dragleave", () => zone.classList.remove("dragover"));
    zone.addEventListener("drop", (event) => {
      event.preventDefault();
      zone.classList.remove("dragover");
      const file = event.dataTransfer.files[0];
      if (file) setImage(file, file.name);
    });
    document.addEventListener("paste", (event) => {
      const item = [...(event.clipboardData ? event.clipboardData.items : [])].find((i) => i.type.startsWith("image/"));
      if (item) setImage(item.getAsFile(), "Ảnh đã dán");
    });
    document.querySelectorAll("[data-demo]").forEach((b) => b.addEventListener("click", () => runDemo(b.dataset.demo)));
    document.querySelectorAll(".segmented [data-mode]").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));
    $("#add-form").addEventListener("submit", addFromForm);
    $("#seed").addEventListener("click", () => {
      resetSampleContacts();
      $("#seed").textContent = "Đã nạp lại dữ liệu mẫu";
    });
    $("#clear-book").addEventListener("click", () => {
      if (window.confirm("Xóa toàn bộ sổ tin cậy trên máy này?")) saveBook({ contacts: [] });
    });
    $("#alarm-close").addEventListener("click", () => {
      $("#alarm").close();
      $("#result-title").scrollIntoView({ behavior: "smooth", block: "start" });
    });

    const demo = new URLSearchParams(location.search).get("demo");
    if (demo && DEMOS[demo]) runDemo(demo);
  }

  // Exposed for manual checks in the browser console only.
  window.trustGateTrustBook = { parseVietQR, findCues, decide };
  init();
})();
