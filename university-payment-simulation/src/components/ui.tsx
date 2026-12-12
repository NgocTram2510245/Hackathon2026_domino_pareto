import type { ReactNode } from 'react'
import { ArrowLeft, ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'

export function Steps({ current }: { current: number }) {
  return <ol className="steps" aria-label="Tiến độ thanh toán">
    {['Tra cứu học phí', 'Thông tin học phí', 'Phương thức', 'Mã QR'].map((label, index) =>
      <li key={label} className={index + 1 <= current ? 'reached' : ''} aria-current={current === index + 1 ? 'step' : undefined}>
        <span>{index + 1}</span><b>{label}</b>{index < 3 && <ChevronRight size={15} aria-hidden="true" />}
      </li>,
    )}
  </ol>
}

export function FlowPage({ step, back, kicker, title, intro, children }: {
  step: number; back: string; kicker: string; title: string; intro: string; children: ReactNode
}) {
  return <section className="wrap flow">
    <Link className="back-link" to={back}><ArrowLeft size={17} /> Quay lại</Link>
    <Steps current={step} />
    <div className="flow-heading"><p className="eyebrow">{kicker}</p><h1>{title}</h1><p>{intro}</p></div>
    {children}
  </section>
}
