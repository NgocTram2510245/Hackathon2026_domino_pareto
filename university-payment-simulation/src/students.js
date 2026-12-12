// IDs, amounts and invoice references match the corresponding fixtures in demo/dynamic.
export const university = "Trường Demo UTE";
export const tuitionPeriod = "Học kỳ I · Năm học 2026–2027";
export const tuitionAudience = "Sinh viên đại học chính quy";
export const paymentFee = 0;

export const students = new Map([
  ["SV001", { id: "SV001", name: "Sinh viên Demo 01", faculty: "Điện - Điện tử", amount: 12500000, invoice: "INV-SV001" }],
  ["SV002", { id: "SV002", name: "Sinh viên Demo 02", faculty: "Công nghệ thông tin", amount: 12500000, invoice: "INV-SV002" }],
  ["SV003", { id: "SV003", name: "Sinh viên Demo 03", faculty: "Cơ khí", amount: 14800000, invoice: "INV-SV003" }],
]);

const currency = new Intl.NumberFormat("vi-VN");

export function formatAmount(amount) {
  return currency.format(amount) + " VNĐ";
}

// A zero fee is written as text: a second amount such as "0 VNĐ" would make the
// tuition amount on the page ambiguous for TrustGate.
export function formatFee(fee) {
  return fee > 0 ? formatAmount(fee) : "Miễn phí";
}

// The same portal runs on two local hostnames. The registered one
// (demo-ute.localhost) shows the school's QR. The look-alike one plays the scam
// copy: same page, same amount and invoice, but its QR pays another synthetic
// account. Any other host (e.g. 127.0.0.1) shows the school's QR.
export const lookalikeHost = "demo-ute-hocphi.localhost";

export function qrImagePath(studentId, hostname = window.location.hostname) {
  const folder = hostname === lookalikeHost ? "/fixtures/lookalike/" : "/fixtures/";
  return folder + studentId + ".png";
}

