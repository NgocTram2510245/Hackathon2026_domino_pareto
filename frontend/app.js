// Hackathon HCMUTE 2026 — Frontend App (Tailwind + Chart.js + Fetch API)
// Doi USE_MOCK = true neu Uyen muon code giao dien doc lap truoc khi Backend xong!
const USE_MOCK = false;
const API_BASE = ""; // Mac dinh cung host http://localhost:8000

let riskChartInstance = null;

function escapeText(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);
}

function showBanner(msg, isError = false) {
  const el = document.getElementById("statusBanner");
  el.textContent = msg;
  el.className = isError
    ? "mb-4 p-3 rounded-xl text-sm font-semibold bg-red-950/70 border border-red-500/60 text-red-200"
    : "mb-4 p-3 rounded-xl text-sm font-semibold bg-emerald-950/70 border border-emerald-500/60 text-emerald-200";
  el.classList.remove("hidden");
}

function switchTab(name) {
  ["ingest", "dashboard", "audit"].forEach(t => {
    document.getElementById("tab-" + t).classList.toggle("hidden", t !== name);
    document.getElementById("btn-" + t).classList.toggle("tab-active", t === name);
  });
  if (name === "dashboard") loadDashboard();
  if (name === "audit") loadAudit();
}

async function checkHealth() {
  const badge = document.getElementById("healthBadge");
  try {
    const r = await fetch(`${API_BASE}/health`);
    if (r.ok) {
      badge.textContent = "🟢 FastAPI Online";
      badge.className = "text-xs px-3 py-1 rounded-full bg-emerald-950 border border-emerald-600 text-emerald-300 font-semibold";
      return;
    }
  } catch {}
  badge.textContent = "🔴 Chưa bật Backend";
  badge.className = "text-xs px-3 py-1 rounded-full bg-red-950 border border-red-600 text-red-300 font-semibold";
}

function renderIngestResult(job) {
  document.getElementById("ingestResultCard").classList.remove("hidden");
  document.getElementById("ingestStats").innerHTML = `
    <div class="p-3 rounded-xl bg-slate-900 border border-slate-700"><div class="text-xs text-slate-400">Tổng dòng</div><div class="text-2xl font-bold">${job.total_rows}</div></div>
    <div class="p-3 rounded-xl bg-emerald-950/50 border border-emerald-700"><div class="text-xs text-emerald-300">Hợp lệ đã lưu</div><div class="text-2xl font-bold text-emerald-400">${job.valid_rows}</div></div>
    <div class="p-3 rounded-xl bg-amber-950/50 border border-amber-700"><div class="text-xs text-amber-300">Trùng lặp đã chặn</div><div class="text-2xl font-bold text-amber-400">${job.duplicate_rows}</div></div>
    <div class="p-3 rounded-xl bg-red-950/50 border border-red-700"><div class="text-xs text-red-300">Dòng bẩn bị loại</div><div class="text-2xl font-bold text-red-400">${job.invalid_rows}</div></div>
  `;
  const errBox = document.getElementById("ingestErrors");
  if (!job.errors || !job.errors.length) {
    errBox.innerHTML = `<div class="text-xs text-emerald-400">✅ Không phát hiện dòng lỗi hay trùng lặp.</div>`;
  } else {
    errBox.innerHTML = `<div class="text-xs font-bold text-amber-300 mb-1">Chi tiết dòng bị chặn/loại (không làm crash hệ thống):</div>` +
      job.errors.map(e => `<div class="text-xs p-2 rounded bg-slate-900 border border-slate-700 mb-1">Dòng #${e.row_index} (${escapeText(e.source_key || "trống")}): <span class="text-red-300">${escapeText(e.reason)}</span></div>`).join("");
  }
}

async function ingestDemo() {
  showBanner("⏳ Đang nạp bộ dữ liệu demo qua Pipeline...");
  try {
    const r = await fetch(`${API_BASE}/api/ingest/demo`, { method: "POST" });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || "Lỗi nạp demo");
    renderIngestResult(data);
    showBanner(`✅ Hoàn tất Job #${data.job_id}: lưu ${data.valid_rows} dòng sạch, chặn ${data.duplicate_rows} trùng & ${data.invalid_rows} bẩn! Bấm Tab 2 để xem Dashboard.`);
  } catch (err) {
    showBanner("❌ " + err.message, true);
  }
}

async function uploadCsv() {
  const input = document.getElementById("csvFile");
  if (!input.files.length) return showBanner("⚠️ Hãy chọn file .csv trước!", true);
  const fd = new FormData();
  fd.append("file", input.files[0]);
  showBanner("⏳ Đang tải & chuẩn hóa file CSV...");
  try {
    const r = await fetch(`${API_BASE}/api/ingest/csv`, { method: "POST", body: fd });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || "Lỗi upload CSV");
    renderIngestResult(data);
    showBanner(`✅ Đã xử lý ${data.source_name}: ${data.valid_rows} dòng hợp lệ.`);
  } catch (err) {
    showBanner("❌ " + err.message, true);
  }
}

function levelBadge(lvl) {
  if (lvl === "HIGH") return `<span class="px-2 py-0.5 rounded bg-red-900/70 text-red-300 font-bold">HIGH</span>`;
  if (lvl === "MEDIUM") return `<span class="px-2 py-0.5 rounded bg-amber-900/70 text-amber-300 font-bold">MEDIUM</span>`;
  return `<span class="px-2 py-0.5 rounded bg-emerald-900/70 text-emerald-300 font-bold">LOW</span>`;
}

function showDetail(item) {
  document.getElementById("detailBox").innerHTML = `
    <div class="space-y-2">
      <div class="flex justify-between items-center">
        <span class="font-bold text-sky-300">${escapeText(item.source_key)} — ${escapeText(item.title)}</span>
        ${levelBadge(item.risk_level)}
      </div>
      <div class="text-xs text-slate-400">Chỉ số A: <b>${item.metric_a}</b> · Chỉ số B: <b>${item.metric_b}</b> · Điểm: <b>${item.risk_score}/100</b> · Nguồn AI: <code class="text-emerald-300">${item.ai_source}</code></div>
      <div class="p-2.5 rounded-lg bg-slate-900 border border-slate-700 text-xs">
        <div class="font-bold text-amber-300 mb-1">Bằng chứng Rules/SQL:</div>
        <div>${item.rule_reasons.length ? escapeText(item.rule_reasons.join(" · ")) : "Không có cờ cảnh báo."}</div>
      </div>
      <div class="p-2.5 rounded-lg bg-slate-900 border border-slate-700 text-xs">
        <div class="font-bold text-sky-300 mb-1">Tóm tắt &amp; Khuyến nghị:</div>
        <div class="mb-1">${escapeText(item.ai_summary)}</div>
        <div class="text-emerald-300">👉 ${escapeText(item.ai_recommendation)}</div>
      </div>
    </div>`;
}

async function loadDashboard() {
  if (USE_MOCK) return;
  try {
    const [sumRes, itemsRes] = await Promise.all([
      fetch(`${API_BASE}/api/dashboard/summary`),
      fetch(`${API_BASE}/api/items?limit=100`),
    ]);
    const summary = await sumRes.json();
    const items = await itemsRes.json();

    document.getElementById("kpiGrid").innerHTML = `
      <div class="card p-4"><div class="text-xs text-slate-400">Tổng bản ghi sạch</div><div class="text-2xl font-bold text-sky-400">${summary.total_items}</div></div>
      <div class="card p-4"><div class="text-xs text-slate-400">Mức HIGH (Cần xử lý)</div><div class="text-2xl font-bold text-red-400">${summary.high_risk_count}</div></div>
      <div class="card p-4"><div class="text-xs text-slate-400">Điểm rủi ro trung bình</div><div class="text-2xl font-bold text-amber-300">${summary.avg_risk_score}</div></div>
      <div class="card p-4"><div class="text-xs text-slate-400">Dòng bẩn/trùng đã chặn</div><div class="text-2xl font-bold text-emerald-400">${summary.total_rejected_or_dup_rows}</div></div>
    `;

    const tbody = document.getElementById("itemsTableBody");
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="py-4 text-center text-slate-400">Chưa có dữ liệu. Hãy sang Tab 1 bấm "Nạp nhanh Bộ Dữ Liệu Demo"!</td></tr>`;
    } else {
      tbody.innerHTML = items.map((it, idx) => `
        <tr onclick="window._pickItem(${idx})" class="border-b border-slate-800 hover:bg-slate-800/70 cursor-pointer">
          <td class="py-2 px-2 font-mono text-sky-300">${escapeText(it.source_key)}</td>
          <td class="py-2 px-2">${escapeText(it.title)}</td>
          <td class="py-2 px-2 text-slate-400">${escapeText(it.category)}</td>
          <td class="py-2 px-2 font-bold">${it.risk_score}</td>
          <td class="py-2 px-2">${levelBadge(it.risk_level)}</td>
          <td class="py-2 px-2 font-mono text-slate-400">${it.ai_source}</td>
        </tr>`).join("");
      window._itemsCache = items;
      window._pickItem = idx => showDetail(window._itemsCache[idx]);
      showDetail(items[0]);
    }

    if (typeof Chart !== "undefined") {
      const ctx = document.getElementById("riskChart").getContext("2d");
      if (riskChartInstance) riskChartInstance.destroy();
      riskChartInstance = new Chart(ctx, {
        type: "doughnut",
        data: {
          labels: ["HIGH", "MEDIUM", "LOW"],
          datasets: [{
            data: [summary.high_risk_count, summary.medium_risk_count, summary.low_risk_count],
            backgroundColor: ["#ef4444", "#f59e0b", "#10b981"],
            borderColor: "#1e293b",
            borderWidth: 2,
          }],
        },
        options: { plugins: { legend: { labels: { color: "#cbd5e1" } } } },
      });
    }
  } catch (err) {
    showBanner("❌ Không tải được Dashboard: " + err.message, true);
  }
}

async function loadAudit() {
  try {
    const [jRes, aRes] = await Promise.all([fetch(`${API_BASE}/api/jobs`), fetch(`${API_BASE}/api/audit`)]);
    const jobs = await jRes.json();
    const audits = await aRes.json();
    document.getElementById("jobsList").innerHTML = jobs.length
      ? jobs.map(j => `<div class="p-2 rounded bg-slate-900 border border-slate-700"><b>Job #${j.job_id}</b> (${escapeText(j.source_name)}) — Tổng: ${j.total_rows} | Sạch: <span class="text-emerald-400">${j.valid_rows}</span> | Trùng: <span class="text-amber-300">${j.duplicate_rows}</span> | Lỗi: <span class="text-red-400">${j.invalid_rows}</span></div>`).join("")
      : `<div class="text-slate-400">Chưa có job nào.</div>`;
    document.getElementById("auditList").innerHTML = audits.length
      ? audits.map(a => `<div>[${escapeText(a.created_at)}] <b>${escapeText(a.action)}</b> (${escapeText(a.entity_ref)}) → ${escapeText(a.detail)}</div>`).join("")
      : `<div class="text-slate-400">Chưa có audit log.</div>`;
  } catch {}
}

checkHealth();
