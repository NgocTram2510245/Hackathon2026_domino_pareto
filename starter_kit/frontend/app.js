const sample = { label: "Bản ghi thử nghiệm", score: 72 };
const tabs = document.querySelectorAll("[data-tab]");
const sections = document.querySelectorAll("main > section");
const demoButtons = document.querySelectorAll("[data-demo]");
const health = document.querySelector("#health");
const demoStatus = document.querySelector("#demo-status");
const demoResult = document.querySelector("#demo-result");
let sampleChart;

document.querySelector("#sample").textContent = JSON.stringify(sample, null, 2);

function showChart() {
  const dataSection = document.querySelector("#data");
  if (sampleChart || dataSection.hidden || !window.Chart) return;
  document.querySelector("#chart-box").hidden = false;
  sampleChart = new window.Chart(document.querySelector("#sample-chart"), {
    type: "bar",
    data: {
      labels: ["Điểm mẫu"],
      datasets: [{ data: [sample.score], backgroundColor: "#157e74" }],
    },
    options: {
      indexAxis: "y",
      scales: { x: { min: 0, max: 100 } },
      plugins: { legend: { display: false } },
    },
  });
}

for (const tab of tabs) {
  tab.addEventListener("click", () => {
    for (const button of tabs) {
      if (button === tab) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    }
    for (const section of sections) section.hidden = section.id !== tab.dataset.tab;
    showChart();
  });
}
document.querySelector("#chart-library").addEventListener("load", showChart);

async function checkHealth() {
  health.textContent = "Đang kiểm tra FastAPI và SQLite…";
  try {
    const response = await fetch("/health");
    if (!response.ok) throw new Error("Health check failed");
    const status = await response.json();
    const mode = status.ai_mode === "gemini_configured" ? "đã cấu hình Gemini" : "fallback offline";
    health.textContent = "FastAPI và SQLite đang hoạt động. Chế độ AI " + mode + ".";
  } catch {
    health.textContent = "Chưa kiểm tra được backend. Hãy mở giao diện qua run.bat.";
  }
}

async function runDemo(offline) {
  for (const button of demoButtons) button.disabled = true;
  demoResult.hidden = true;
  demoStatus.textContent = "Đang xử lý bản ghi mẫu…";
  try {
    const response = await fetch("/api/ai/demo?offline=" + offline, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(sample),
    });
    if (!response.ok) throw new Error("Demo request failed");
    const result = await response.json();
    demoResult.textContent = JSON.stringify(result, null, 2);
    demoResult.hidden = false;
    demoStatus.textContent = result.source === "fallback"
      ? "Đã nhận kết quả từ fallback offline."
      : "Đã nhận kết quả từ Gemini.";
  } catch {
    demoStatus.textContent = "Chưa chạy được mẫu. Kiểm tra cửa sổ backend và thử lại.";
  } finally {
    for (const button of demoButtons) button.disabled = false;
  }
}

for (const button of demoButtons) {
  button.addEventListener("click", () => runDemo(button.dataset.demo === "offline"));
}
document.querySelector("#check-health").addEventListener("click", checkHealth);
checkHealth();
