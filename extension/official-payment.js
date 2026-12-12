/* Shared by the popup and the web scan view. All API text is assigned as textContent. */
(function () {
  const labels = {
    OFFICIAL_NOTICE_MATCHED: "Thông báo áp dụng khớp với yêu cầu",
    OFFICIAL_NOTICE_CONFLICT: "Phát hiện bất nhất với công văn",
    OFFICIAL_NOTICE_NOT_FOUND: "Chưa tìm thấy thông báo phù hợp",
    OFFICIAL_SOURCE_UNAVAILABLE: "Chưa truy xuất được nguồn xác minh",
    NOTICE_OUTDATED: "Tìm thấy thông báo của kỳ thu đã qua",
    PERSONAL_AMOUNT_UNVERIFIED: "Chưa xác minh số tiền cá nhân",
    DOCUMENT_UNREADABLE: "Chưa đọc được tài liệu",
    OFFICIAL_DOCUMENT_CONFLICT: "Các tài liệu cần được đối chiếu thêm",
  };
  const evidenceLabels = {
    SUPPORTING_EVIDENCE: "Tài liệu xác nhận",
    CONFLICTING_EVIDENCE: "Tài liệu ghi mức thu khác",
    RELATED_DOCUMENT: "Tài liệu liên quan",
    OUTDATED_DOCUMENT: "Tài liệu đã cũ",
  };
  const fieldLabels = {
    payment_type: "Khoản thu", academic_year: "Năm học", semester: "Học kỳ", target_group: "Đối tượng",
    deadline: "Hạn nộp", payment_method: "Phương thức", document_reference: "Số văn bản", amount: "Số tiền",
  };
  const fieldStatuses = { MATCHED: "Khớp", MISMATCHED: "Khác", PARTIAL_MATCH: "Khớp một phần",
    NOT_FOUND: "Chưa tìm thấy", UNKNOWN: "Chưa xác minh" };
  const expiredDeadlineMessage = "Hạn nộp công bố đã qua.";

  function statusMessage(el, message) {
    return el("p", {
      class: message === expiredDeadlineMessage ? "official-payment-expired" : null,
      text: message,
    });
  }

  function sourceLink(el, value, label) {
    try {
      const url = new URL(value);
      if (url.protocol === "https:" && !url.username && !url.password && !url.port) {
        return el("a", { href: url.href, target: "_blank", rel: "noopener noreferrer", text: label });
      }
    } catch {
      return null;
    }
    return null;
  }

  globalThis.renderOfficialPayment = function (el, result) {
    if (!result?.claim?.payment_requested) return null;
    const money = (value) => Number.isFinite(value) ? `${value.toLocaleString("vi-VN")} VNĐ` : null;
    const amounts = [
      ["Yêu cầu", money(result.claimed_amount)],
      ["Mức thu công bố", money(result.official_amount)],
      ["Chênh lệch", result.difference_amount ? `${result.difference_amount > 0 ? "+" : ""}${money(result.difference_amount)}` : null],
    ].filter(([, value]) => value);
    const officialCitations = (result.official_citations || []).filter((citation) =>
      citation.source_validation_status === "OFFICIAL" && citation.source_url);
    const noticesWithPdf = new Set(officialCitations
      .filter((citation) => citation.page_number && citation.notice_url && citation.document_number)
      .map((citation) => citation.notice_url));
    const citations = officialCitations.filter((citation) => !noticesWithPdf.has(citation.source_url));
    const sources = result.sources_checked || [];
    const fields = (result.field_comparisons || []).filter((field) =>
      fieldLabels[field.field] && fieldStatuses[field.status] && (field.claimed_value ?? field.official_value) != null);
    return el("section", { class: "official-payment" },
      el("h3", { text: "Xác minh yêu cầu đóng tiền" }),
      el("strong", { text: labels[result.status] || "Cần thêm bằng chứng áp dụng" }),
      statusMessage(el, result.message),
      amounts.length ? el("dl", {}, amounts.map(([name, value]) =>
        el("div", {}, el("dt", { text: name }), el("dd", { text: value })))) : null,
      fields.length ? el("details", {}, el("summary", { text: "Chi tiết đối chiếu" }),
        el("ul", {}, fields.map((field) =>
          el("li", { text: `${fieldLabels[field.field]} · ${fieldStatuses[field.status]}` })))) : null,
      result.material_conflict ? el("p", { text: "Hãy đối chiếu trên cổng sinh viên hoặc liên hệ đơn vị tài chính trước khi thanh toán." }) : null,
      citations.map((citation, index) => el("details", {
        open: index === 0 || citation.relevance_status === "CONFLICTING_EVIDENCE" ? "" : null,
      },
        el("summary", { text: `${evidenceLabels[citation.relevance_status] || "Tài liệu"} · ${citation.title}` }),
        el("p", { text: [
          citation.document_number || "Không có số văn bản được công bố",
          citation.published_at, citation.issuing_department,
          citation.page_number ? `Trang ${citation.page_number}` : null,
        ].filter(Boolean).join(" · ") }),
        el("blockquote", { text: citation.quoted_text }),
        (citation.evidence_spans || []).filter((span) => span.field === "deadline" && span.quoted_text !== citation.quoted_text)
          .map((span) => el("blockquote", { text: span.quoted_text })),
        statusMessage(el, citation.reason),
        sourceLink(el, citation.source_url, citation.page_number ? "Mở PDF công văn gốc" : "Xem thông báo của trường"))),
      sources.length ? el("details", {}, el("summary", { text: `Nguồn đã kiểm tra (${sources.length})` }),
        el("ul", {}, sources.map((source) => el("li", {},
          source.status === "SOURCE_REJECTED" ? el("span", { text: source.url }) : sourceLink(el, source.url, source.url),
          el("span", { text: source.status === "CACHE_HIT" ? " · Bản lưu" :
            source.status === "READ" ? " · Đã đọc" : " · Chưa đọc được" }))))) : null,
      result.search_limit_reached ? el("p", { text: "Lượt tìm đã đạt giới hạn thời gian hoặc số tài liệu." }) : null);
  };
})();
