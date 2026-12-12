// IDs, amounts and invoice references match the corresponding fixtures in demo/dynamic.
export const university = "Trường Demo UTE";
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

