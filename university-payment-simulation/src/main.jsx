import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Navigate, Outlet, Route, Routes, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { formatAmount, formatFee, paymentFee, qrImagePath, students, tuitionAudience, tuitionPeriod, university } from "./students.js";
import "./styles.css";

const paymentMethods = ["ACB", "VNPAY", "BIDV", "AGRIBANK"];
const scenarios = new Map([
  ["valid", "Thanh toán đúng khoản"],
  ["destination", "Tài khoản nhận thay đổi"],
  ["journey", "Thông tin đổi giữa các bước"],
  ["unrelated", "QR chỉ để minh họa"],
  ["recovery", "QR trong khung ảnh được cô lập"],
]);

function paymentUrl(pathname, studentId, scenario) {
  const query = new URLSearchParams({ student_id: studentId });
  if (scenario !== "valid") query.set("scenario", scenario);
  return { pathname, search: `?${query}` };
}
const historicalInvoices = [
  { id: "DEMO-H001", created: "11/09/2026 18:52:03", expires: "11/09/2026 19:52:03", amount: 23000000 },
  { id: "DEMO-H002", created: "10/04/2026 19:54:12", expires: "12/04/2026 19:54:12", amount: 2500000 },
];
const bankingApps = [
  "ACB", "Agribank", "BIDV", "Vietcombank", "VietinBank", "Techcombank",
  "MB", "VPBank", "Sacombank", "TPBank", "HDBank", "VIB",
  "SHB", "MSB", "OCB", "SeABank", "Nam A Bank", "PVcomBank",
  "Eximbank", "LPBank", "ABBank",
];

const images = import.meta.glob(["../images/page1/{vnpay,vnpayqr,vietcombank}.png", "../images/page2/{VnPayQR,BIDV}.png", "../images/page3/*.{png,jpg,jpe}"], {
  eager: true, query: "?url", import: "default",
});
const appImages = {
  ACB: "acb.png", Agribank: "agri.png", BIDV: "bidv.jpe", Vietcombank: "vcb.png",
  VietinBank: "viettin.jpg", Techcombank: "techcom.png", MB: "mb_bank.jpe", VPBank: "VP_Bank.jpe",
  Sacombank: "sacombank.jpg", TPBank: "TP_BANK.jpe", HDBank: "hdbank.jpg", VIB: "VIB.png",
  SHB: "Logo-SHB.png", OCB: "ocb.png", SeABank: "SeABank.jpg", "Nam A Bank": "Logo-Nam-A-Bank.png",
  PVcomBank: "PVBank.jpe", Eximbank: "eximbank.jpg", LPBank: "LP Bank.png", ABBank: "ABBank.png",
};
const partnerImages = { VNPAY: "vnpay.png", "VNPAY QR": "vnpayqr.png", Vietcombank: "vietcombank.png" };
const methodImages = { ACB: "page3/acb.png", VNPAY: "page2/VnPayQR.png", BIDV: "page2/BIDV.png", AGRIBANK: "page3/agri.png" };

function ProviderGraphic({ path, name }) {
  return path
    ? <img className="provider-graphic" src={images["../images/" + path]} alt={name} />
    : <span className="provider-fallback"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m2 8 10-5 10 5H2zm3 3v7m5-7v7m5-7v7m4-7v7M2 21h20" /></svg>{name}</span>;
}

function ContactMarks() {
  return <svg className="contact-marks" viewBox="0 0 56 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
    <circle cx="12" cy="12" r="10"/><ellipse cx="12" cy="12" rx="4" ry="10"/><path d="M2 12h20"/>
    <rect x="32" y="4" width="22" height="16" rx="2"/><path d="m33 6 10 8 10-8"/>
  </svg>;
}

function PortalLinks({ showHome = false }) {
  return <>
    {showHome && <Link to="/">Trang chủ</Link>}
    <Link to="/official-notice-demo">Thử đối chiếu khoản thu</Link>
    <HashLink id="gioi-thieu">Giới thiệu</HashLink>
    <HashLink id="huong-dan">Hướng dẫn</HashLink>
    <HashLink id="lien-he">Liên hệ</HashLink>
  </>;
}

const noticeExamples = {
  matched: ["Thông báo khớp", "phí thực hành", 1500000, 1, "2026–2027", 2026],
  amount: ["Sai số tiền", "phí thực hành", 2500000, 1, "2026–2027", 2026],
  missing: ["Chưa tìm thấy thông báo", "phí ký túc xá", 1500000, 1, "2026–2027", 2026],
  related: ["Thông báo cho khóa khác", "phí thực hành", 2500000, 1, "2026–2027", 2025],
  outdated: ["Chỉ có thông báo năm trước", "phí thực hành", 2500000, 1, "2027–2028", 2026],
  destination: ["Thông báo khớp, đích QR khác", "học phí", 12500000, 2, "2026–2027", 2026],
  personal: ["Học phí theo tín chỉ", "học phí", 8500000, 1, "2026–2027", 2026],
};

function OfficialNoticeDemo() {
  const [params] = useSearchParams();
  const scenario = params.get("case");
  const [label, fee, amount, term, year, cohort] = Object.hasOwn(noticeExamples, scenario)
    ? noticeExamples[scenario] : noticeExamples.matched;
  return <main className="payment-hero">
    <div className="hero-container">
      <h1>Đối chiếu khoản thu mô phỏng</h1>
      <article>
        <h2>{label}</h2>
        <p>{university} yêu cầu sinh viên chính quy khóa {cohort} đóng {fee} học kỳ {term} năm học {year}.</p>
        <p>Số tiền phải thanh toán: {formatAmount(amount)}.</p>
        {scenario === "destination" && <>
          <p>Thanh toán học phí {formatAmount(amount)} bằng VietQR. Tài khoản 000DEMOFEE, BIN 000000.</p>
          <img src="/fixtures/lookalike/SV001.png" alt="Mã VietQR mô phỏng" width="220" height="220" />
        </>}
      </article>
      <nav aria-label="Kịch bản khoản thu"><ul>{Object.entries(noticeExamples).map(([key, [name]]) =>
        <li key={key}><Link to={`?case=${key}`}>{name}</Link></li>)}</ul></nav>
    </div>
  </main>;
}

function HashLink({ id, children }) {
  return <Link to={{ pathname: "/", hash: "#" + id }}>{children}</Link>;
}

function UniversityLayout() {
  return <>
    <nav className="top-navigation" aria-label="Điều hướng cổng thanh toán">
      <div className="navigation-container">
        <svg className="announcement" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M3 9h4l10-4v14L7 15H3zM7 15l2 6h3l-2-5M20 9l2-2m-2 8 2 2m-2-5h3" />
        </svg>
        <div className="navigation-links"><PortalLinks showHome /></div>
      </div>
    </nav>
    <header className="university-header">
      <div className="header-container">
        <Link className="university-identity" to="/">
          <svg viewBox="0 0 48 48" aria-hidden="true">
            <path fill="#0567AD" d="M24 2 44 10v14c0 10-8 17-20 22C12 41 4 34 4 24V10z" />
            <path fill="none" stroke="#a8d9f4" d="m24 5 17 7v12c0 8-6 14-17 19C13 38 7 32 7 24V12z" />
            <path fill="none" stroke="#fff" strokeWidth="2" d="M24 18c-4-3-8-3-13-2v13c5-1 9 0 13 3 4-3 8-4 13-3V16c-5-1-9-1-13 2zm0 0v14" />
          </svg>
          <span><strong>{university}</strong><small>Demo University</small></span>
        </Link>
        <div><span className="portal-title">Cổng thanh toán trực tuyến</span>
          <div className="simulation-notice"><strong>DEMO</strong> · Không thanh toán thật</div>
        </div>
      </div>
    </header>
    <Outlet />
    <footer className="university-footer" id="lien-he">
      <div className="footer-container">
        <section>
          <h2>Về trường</h2>
          <dl className="footer-contact">
            <div><dt>Địa chỉ</dt><dd>Khuôn viên mô phỏng</dd></div>
            <div><dt>Điện thoại</dt><dd>—</dd></div>
            <div><dt>Fax</dt><dd>—</dd></div>
            <div><dt>Email</dt><dd>—</dd></div>
          </dl>
        </section>
        <section>
          <h2>Hỗ trợ</h2>
          <div className="footer-links"><PortalLinks /></div>
          <h2 className="footer-connect">Kết nối</h2>
          <ContactMarks />
        </section>
      </div>
      <div className="footer-strip"><div>{university} · Cổng thanh toán mô phỏng</div></div>
    </footer>
  </>;
}

function Home() {
  const navigate = useNavigate();
  const [id, setId] = useState("");
  const [error, setError] = useState("");
  const [partnerOffset, setPartnerOffset] = useState(0);
  const [scenario, setScenario] = useState("valid");
  const partners = ["VNPAY", "VNPAY QR", "Vietcombank"];

  function search(event) {
    event.preventDefault();
    const studentId = id.trim().toUpperCase();
    if (!students.has(studentId)) {
      setError(studentId ? "Không tìm thấy mã sinh viên." : "Vui lòng nhập mã sinh viên.");
      return;
    }
    navigate(paymentUrl("/student-payment", studentId, scenario));
  }

  return <main className="payment-hero" data-trustgate-payment-step="LOGIN_PAGE">
    <div className="hero-container">
      <div className="hero-content">
        <section className="introduction" id="gioi-thieu">
          <h1>Hệ thống thanh toán trực tuyến</h1>
          <p>Cổng thanh toán trực tuyến mô phỏng được sử dụng để minh họa quy trình người học thanh toán học phí và các khoản thu khác tại trường đại học.</p>
          <p>- Cổng thanh toán trực tuyến tạo sự thuận tiện cho người học trong quá trình thanh toán học phí và các khoản phải nộp khác.</p>
          <p>- Có thể sử dụng nhiều phương thức thanh toán và kiểm tra được tình trạng học phí.</p>
          <p>- Thanh toán học phí nhanh chóng, không phải xếp hàng chờ, không giới hạn không gian và thời gian.</p>
          <p>- Phụ huynh, người thân có thể thực hiện quy trình đóng học phí minh họa cho người học.</p>
        </section>
        <form className="student-search" id="huong-dan" onSubmit={search}>
          <input
            name="student_id"
            aria-label="Mã sinh viên/Mã hợp đồng"
            aria-invalid={Boolean(error)}
            aria-describedby={error ? "lookup-error" : undefined}
            placeholder="Mã sinh viên/Mã hợp đồng"
            value={id}
            onChange={(event) => { setId(event.target.value); setError(""); }}
            autoComplete="off"
          />
          <button className="search-button primary-button" type="submit">
            Tìm kiếm
            <svg viewBox="0 0 42 22" className="search-arrow" aria-hidden="true">
              <path d="M1 11h38m-9-8 9 8-9 8" fill="none" stroke="currentColor" strokeWidth="2" />
            </svg>
          </button>
          {error && <p className="lookup-error" id="lookup-error" role="alert">{error}</p>}
        </form>
        <label className="demo-scenario">Kịch bản mô phỏng
          <select value={scenario} onChange={(event) => setScenario(event.target.value)}>
            {[...scenarios].map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      </div>
      <section className="payment-partners" aria-label="Đối tác thanh toán mô phỏng">
        <button type="button" className="partner-arrow" aria-label="Đối tác trước" onClick={() => setPartnerOffset((partnerOffset + 2) % 3)}>‹</button>
        {partners.map((_, index) => {
          const partner = partners[(partnerOffset + index) % partners.length];
          return <div className="payment-partner-tile" key={partner}><ProviderGraphic path={"page1/" + partnerImages[partner]} name={partner} /></div>;
        })}
        <button type="button" className="partner-arrow" aria-label="Đối tác tiếp theo" onClick={() => setPartnerOffset((partnerOffset + 1) % 3)}>›</button>
      </section>
    </div>
  </main>;
}

function StudentPayment({ student, scenario }) {
  const navigate = useNavigate();
  const [method, setMethod] = useState("");
  const fields = [
    ["student_id", "MSSV", student.id],
    ["full_name", "Họ và tên sinh viên", student.name],
    ["faculty", "Khoa", student.faculty],
    ["tuition_amount", "Số tiền nợ học phí", formatAmount(student.amount)],
  ];

  function submit(event) {
    event.preventDefault();
    if (method !== "VNPAY") return;
    navigate(paymentUrl(scenario === "journey" ? "/payment-gateway" : "/qr-payment", student.id, scenario),
      { state: { method } });
  }

  return <main className="payment-hero" data-trustgate-payment-step={method ? "PAYMENT_METHOD_SELECTION" : "TUITION_INFORMATION_PAGE"}>
    <div className="student-payment-container">
      <section className="payment-panel" aria-labelledby="student-info-heading">
        <h2 id="student-info-heading">Thông tin sinh viên</h2>
        <div data-trustgate-tuition-summary>
          <p>{university} yêu cầu đóng học phí {formatAmount(student.amount)} bằng chuyển khoản.
            {" "}MSSV {student.id}. Hóa đơn {student.invoice}.</p>
          <TuitionScope />
        </div>
        {fields.map(([name, label, value]) => <div className="student-information-field" key={name}>
          <label htmlFor={name}>{label}</label>
          <input id={name} name={name} value={value} readOnly />
        </div>)}
      </section>
      <form className="payment-panel payment-method-panel" aria-labelledby="method-heading" onSubmit={submit}>
        <h2 id="method-heading">Hình thức thanh toán</h2>
        <div className="payment-methods">
          {paymentMethods.map((name) => <label className={"payment-method" + (method === name ? " is-selected" : "")} key={name}>
            <input type="radio" name="payment_method" value={name} checked={method === name} onChange={() => setMethod(name)} />
            <ProviderGraphic path={methodImages[name]} name={name} />
          </label>)}
        </div>
        <div className="payment-fee-information" aria-live="polite">
          <p>Phí giao dịch:</p>
          <p>- Phí thanh toán mô phỏng: {formatFee(paymentFee)}</p>
          {method && method !== "VNPAY" && <p>Chọn VNPAY mô phỏng để tiếp tục.</p>}
        </div>
        <p className="payment-instruction">Chọn VNPAY, sau đó nhấn “Thanh toán” để xem mã QR thử nghiệm.</p>
        <div className="payment-action">
          <button className="payment-submit-button primary-button" type="submit" disabled={method !== "VNPAY"}>Thanh toán</button>
        </div>
      </form>
      <section className="invoice-list" aria-labelledby="invoice-list-title">
        <h2 id="invoice-list-title">Danh sách hóa đơn</h2>
        <table aria-labelledby="invoice-list-title">
          <thead><tr>{["Mã hóa đơn", "Ngày tạo", "Ngày hết hạn", "Tổng", "Thanh toán"].map((label) => <th scope="col" key={label}>{label}</th>)}</tr></thead>
          <tbody>
            <tr><td>{student.invoice}</td><td>—</td><td>—</td><td>{formatAmount(student.amount)}</td><td>Chưa thanh toán</td></tr>
            {historicalInvoices.map((invoice) => <tr key={invoice.id}>
              <td>{invoice.id}</td><td>{invoice.created}</td><td>{invoice.expires}</td>
              <td>{formatAmount(invoice.amount)}</td><td>Đã thanh toán</td>
            </tr>)}
          </tbody>
        </table>
      </section>
    </div>
  </main>;
}

function PaymentGateway({ student, scenario }) {
  const requestedStudent = students.get(student.id === "SV001" ? "SV002" : "SV001");
  return <main className="payment-hero" data-trustgate-payment-step="PAYMENT_GATEWAY_PAGE">
    <section className="payment-panel">
      <h1>Cổng VNPAY mô phỏng</h1>
      <p>{university} yêu cầu đóng học phí {formatAmount(requestedStudent.amount)} bằng VietQR.
        {" "}MSSV {requestedStudent.id}. Hóa đơn {requestedStudent.invoice}.</p>
      <TuitionScope />
      <Link className="primary-button" to={paymentUrl("/qr-payment", student.id, scenario)}
        state={{ method: "VNPAY" }}>Hiện mã QR</Link>
    </section>
  </main>;
}

function TuitionScope() {
  return <>
    <p>{tuitionPeriod}</p>
    <p>Đối tượng: {tuitionAudience}</p>
  </>;
}

function QrPayment({ student: original, scenario }) {
  const student = scenario === "journey" ? students.get(original.id === "SV001" ? "SV002" : "SV001") : original;
  const image = scenario === "destination" ? `/fixtures/lookalike/${student.id}.png` : qrImagePath(student.id);
  const invoiceRows = [
    ["Số tiền", formatAmount(student.amount)],
    ["Phí giao dịch", formatFee(paymentFee)],
    ["Tổng tiền", formatAmount(student.amount + paymentFee)],
  ];

  return <div className="qr-payment-page">
    <div className="qr-payment-container">
      <header className="qr-payment-header">
        <Link className="payment-identity" to="/">PAYMENT <span>DEMO</span></Link>
        <span className="payment-language"><strong>VN</strong> | EN</span>
      </header>
      <main data-trustgate-payment-step="QR_PAYMENT_PAGE">
        <div className="qr-payment-content">
          <section className="qr-payment-left" aria-labelledby="qr-heading">
            <h1 className="qr-section-heading" id="qr-heading">Ứng dụng mobile<br />quét mã</h1>
            <p className="qr-instruction">Thanh toán học phí bằng mã VietQR: quét mã bên dưới bằng ứng dụng ngân hàng.</p>
            <div className="payment-identity">PAYMENT <span>QR DEMO</span></div>
            <figure className="qr-figure">
              <div className="qr-frame">
                {scenario === "recovery"
                  ? <iframe title="Ảnh QR mô phỏng trong khung cô lập" sandbox=""
                    srcDoc={`<body style="margin:0;background:white"><img alt="QR mô phỏng" src="${image}" style="width:100%;height:auto"></body>`} />
                  : <img src={image} alt="Mã QR thanh toán kiểm thử" />}
              </div>
              <figcaption className="qr-caption">{scenario === "unrelated" ? "QR này chỉ dùng minh họa." : "Scan to Pay"}</figcaption>
            </figure>
            <p className="simulation-notice"><strong>DEMO</strong> · Mã QR không thực hiện thanh toán thật.</p>
            <h2 className="invoice-heading">Thanh toán hóa đơn</h2>
            <dl className="invoice-details">
              {invoiceRows.map(([label, value], index) => <div className={"invoice-row" + (index === 2 ? " invoice-total" : "")} key={label}>
                <dt>{label}</dt><dd>{value}</dd>
              </div>)}
            </dl>
            <div className="invoice-context" data-trustgate-tuition-summary={scenario === "unrelated" ? undefined : ""}>
              <p>
                {university} yêu cầu đóng học phí {formatAmount(student.amount)} bằng VietQR.
                <br />{tuitionPeriod}
                <br />Đối tượng: {tuitionAudience}
              </p>
              <p>Hóa đơn {student.invoice} · MSSV {student.id}</p>
              {scenario === "destination" && <p>Tài khoản 000DEMOFEE, BIN 000000.</p>}
              <p>{student.name} · Khoa {student.faculty}</p>
            </div>
            <div className="cancel-section">
              <Link className="cancel-button" to={paymentUrl("/student-payment", original.id, scenario)} replace>Hủy</Link>
            </div>
          </section>
          <section aria-labelledby="apps-heading">
            <h2 className="supported-apps-heading" id="apps-heading">Sử dụng ứng dụng hỗ trợ thanh toán QR</h2>
            <ul className="supported-apps-grid">
              {bankingApps.map((name) => <li className="supported-app-tile" key={name}><ProviderGraphic path={appImages[name] && "page3/" + appImages[name]} name={name} /></li>)}
            </ul>
          </section>
        </div>
      </main>
      <footer className="qr-payment-footer"><span className="payment-identity">PAYMENT <span>DEMO</span></span><span>Payment Simulation — Hackathon Demo</span><ContactMarks /></footer>
    </div>
  </div>;
}

function PaymentRoute({ stage = "student" }) {
  const [params] = useSearchParams();
  const { state } = useLocation();
  const student = students.get(params.get("student_id"));
  const requested = params.get("scenario");
  const scenario = scenarios.has(requested) ? requested : "valid";

  if (!student) return <Navigate to="/" replace />;
  if (stage !== "student" && state?.method !== "VNPAY") {
    return <Navigate to={paymentUrl("/student-payment", student.id, scenario)} replace />;
  }
  if (stage === "qr") return <QrPayment student={student} scenario={scenario} />;
  if (stage === "gateway") return <PaymentGateway student={student} scenario={scenario} />;
  return <StudentPayment key={student.id} student={student} scenario={scenario} />;
}

function App() {
  const { pathname, search, hash, key } = useLocation();

  useEffect(() => {
    document.title = pathname === "/qr-payment"
      ? "Thanh toán QR mô phỏng — Trường Demo UTE"
      : "Cổng thanh toán trực tuyến — Trường Demo UTE";
    const target = hash && document.getElementById(hash.slice(1));
    if (target) target.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [pathname, search, hash, key]);

  return <>
    <Routes>
      <Route element={<UniversityLayout />}>
        <Route index element={<Home />} />
        <Route path="official-notice-demo" element={<OfficialNoticeDemo />} />
        <Route path="student-payment" element={<PaymentRoute />} />
      </Route>
      <Route path="payment-gateway" element={<PaymentRoute stage="gateway" />} />
      <Route path="qr-payment" element={<PaymentRoute stage="qr" />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  </>;
}

createRoot(document.getElementById("root")).render(<BrowserRouter><App /></BrowserRouter>);

