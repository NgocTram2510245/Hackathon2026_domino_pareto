import { useEffect, useMemo, useState } from 'react'
import { ArrowRight, Clock3, CreditCard, Landmark, QrCode, RotateCcw, Wallet } from 'lucide-react'
import { Link } from 'react-router-dom'
import { FlowPage } from '../components/ui'
import { demoPayment, encodeQr, trusted } from '../services/qr'
import type { Student, Variant } from '../types/demo'
import { total, vnd } from '../utils/payment'
import { SCHOOL, StudentFacts } from './Tuition'

const alternatives = [
  { name: 'Internet Banking', icon: Landmark },
  { name: 'Thẻ nội địa', icon: CreditCard },
  { name: 'Thẻ quốc tế', icon: CreditCard },
  { name: 'Ví điện tử', icon: Wallet },
]

export function PaymentMethod({ student, suffix }: { student: Student; suffix: string }) {
  return <FlowPage step={3} back={'/university/tuition/details' + suffix} kicker={SCHOOL} title="Chọn phương thức thanh toán" intro="Xem mã QR thử nghiệm cho khoản học phí đã tra cứu.">
    <div className="flow-grid">
      <section className="panel data-panel method-list" aria-label="Phương thức thanh toán">
        <Link className="method interactive" to={'/university/payment/qr' + suffix}>
          <span className="tile-icon"><QrCode size={23} /></span><span><strong>Mã QR</strong><small>Hiển thị mã cho khoản học phí</small></span><ArrowRight size={19} className="card-arrow" />
        </Link>
        {alternatives.map(({ name, icon: Icon }) => <div className="method unavailable" key={name}>
          <span className="tile-icon"><Icon size={21} /></span><strong>{name}</strong><small className="availability">Chưa mở</small>
        </div>)}
      </section>
      <aside className="panel data-panel bill">
        <h2>Tóm tắt học phí</h2>
        <StudentFacts student={student} />
        <div className="total"><span>Tổng số tiền</span><strong>{vnd(total(student))}</strong></div>
      </aside>
    </div>
  </FlowPage>
}

type QrImage = { payload: string; source?: string; error?: boolean }

export function PaymentQr({ student, variant, suffix }: { student: Student; variant: Variant; suffix: string }) {
  const [revision, setRevision] = useState(1)
  const [image, setImage] = useState<QrImage>()
  const payment = useMemo(() => demoPayment(student, variant, revision), [student, variant, revision])
  const { payload } = payment

  useEffect(() => {
    let active = true
    encodeQr(payload).then(
      (source) => { if (active) setImage({ payload, source }) },
      () => { if (active) setImage({ payload, error: true }) },
    )
    return () => { active = false }
  }, [payload])

  const current = image?.payload === payload ? image : undefined

  return <FlowPage step={4} back={'/university/payment' + suffix} kicker={SCHOOL} title="Thanh toán học phí bằng mã QR" intro="Mã QR thử nghiệm dành cho khoản học phí bên dưới.">
    <div className="flow-grid qr-grid">
      <section className="panel qr-panel">
        <h2>Mã QR thử nghiệm</h2>
        <div className="qr-frame" aria-live="polite" aria-busy={!current}>
          {current?.source && <img id="payment-qr" src={current.source} width="248" height="248" alt="Mã QR thanh toán học phí thử nghiệm" />}
          {current?.error && <p role="alert">Không thể tạo mã QR. Hãy thử tạo lại.</p>}
          {!current && <p role="status">Đang tạo mã QR…</p>}
        </div>
        <span className="status"><Clock3 size={15} /> Chờ thanh toán mô phỏng</span>
        <button className="button secondary" type="button" onClick={() => setRevision((value) => value + 1)}>
          <RotateCcw size={17} /> Tạo lại QR thử nghiệm
        </button>
      </section>
      <section className="panel data-panel transfer-details">
        <div className="panel-title"><span className="tile-icon"><Landmark size={22} /></span><h2>Hướng dẫn thanh toán</h2></div>
        <dl className="facts">
          <div><dt>Ngân hàng</dt><dd>{trusted.bankName}</dd></div>
          <div><dt>Mã ngân hàng / BIN</dt><dd>{trusted.bankId} / {trusted.bankBin}</dd></div>
          <div><dt>Số tài khoản thụ hưởng</dt><dd>{trusted.accountNumber}</dd></div>
          <div><dt>Tài khoản trong định dạng VietQR</dt><dd>{trusted.accountNumber.replaceAll('-', '')}</dd></div>
          <div><dt>Tên đơn vị thụ hưởng</dt><dd>{trusted.accountName}</dd></div>
          <div><dt>Nội dung thanh toán</dt><dd>{payment.description}</dd></div>
          <div><dt>Mã hóa đơn</dt><dd>{payment.invoice}</dd></div>
          <div><dt>Mã giao dịch demo</dt><dd>{payment.reference}</dd></div>
        </dl>
        <div className="total"><span>Số tiền</span><strong>{vnd(payment.amount)}</strong></div>
        <StudentFacts student={student} />
      </section>
    </div>
  </FlowPage>
}
