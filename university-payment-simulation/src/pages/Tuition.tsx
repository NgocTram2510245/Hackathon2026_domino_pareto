import { useEffect, useRef, useState } from 'react'
import { ArrowRight, Clock3, GraduationCap, Info, LoaderCircle, ReceiptText, Search } from 'lucide-react'
import { Link } from 'react-router-dom'
import { FlowPage } from '../components/ui'
import students from '../data/students.json' with { type: 'json' }
import type { Student } from '../types/demo'
import { total, vnd } from '../utils/payment'

export const SCHOOL = 'Trường Đại học Kỹ thuật Mẫu'

export function Lookup({ sample, suffix, onStart, onFound }: {
  sample: string; suffix: string; onStart: () => void; onFound: (student: Student) => void
}) {
  const [value, setValue] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  useEffect(() => () => clearTimeout(timer.current), [])

  function lookup(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    onStart()
    const candidate = value.trim().toUpperCase()
    setValue('')
    if (!candidate) {
      setError('Vui lòng nhập mã sinh viên thử nghiệm.')
      return
    }
    setError('')
    setBusy(true)
    timer.current = setTimeout(() => {
      const student = students.find(({ id }) => id === candidate)
      setBusy(false)
      if (student) onFound(student)
      else setError('Không tìm thấy sinh viên trong bộ dữ liệu demo.')
    }, 360)
  }

  return <FlowPage step={1} back={'/' + suffix} kicker={SCHOOL} title="Tra cứu học phí" intro="Nhập mã sinh viên thử nghiệm để xem thông tin học phí.">
    <div className="flow-grid">
      <form className="panel form-panel" onSubmit={lookup} noValidate aria-busy={busy}>
        <div className="panel-title"><span className="tile-icon"><Search size={22} /></span><h2>Thông tin tra cứu</h2></div>
        <label htmlFor="student-id">Mã sinh viên (MSSV)</label>
        <input id="student-id" value={value} onChange={(event) => { setValue(event.target.value); setError('') }}
          placeholder={sample} autoComplete="off" autoCapitalize="characters" spellCheck={false}
          maxLength={24} disabled={busy} aria-invalid={Boolean(error)} aria-describedby="lookup-hint lookup-status" />
        <p id="lookup-hint" className="muted">Chỉ nhập DEMO001 hoặc DEMO002.</p>
        <div id="lookup-status" aria-live="polite">{error && <p className="field-error">{error}</p>}</div>
        <button className="button primary" type="submit" disabled={busy}>{busy ? <><LoaderCircle className="spin" size={18} /> Đang tra cứu…</> : <>Tra cứu <ArrowRight size={18} /></>}</button>
      </form>
      <aside className="panel hint-panel">
        <div className="panel-title"><span className="tile-icon"><Info size={21} /></span><h2>Hướng dẫn tra cứu</h2></div>
        <p>Dùng mã mẫu đã chọn trong bảng điều khiển hoặc thử một trong hai mã sau.</p>
        <div className="sample-list">{students.map((student) => <button key={student.id} disabled={busy} type="button" className="sample-button" onClick={() => { setValue(student.id); setError('') }}>{student.id}</button>)}</div>
      </aside>
    </div>
  </FlowPage>
}

export function StudentFacts({ student }: { student: Student }) {
  return <dl className="facts student-facts">
    <div><dt>Họ và tên</dt><dd>{student.name}</dd></div>
    <div><dt>MSSV thử nghiệm</dt><dd>{student.id}</dd></div>
    <div><dt>Khoa</dt><dd>{student.faculty}</dd></div>
    <div><dt>Học kỳ / Năm học</dt><dd>{student.semester} / {student.academicYear}</dd></div>
  </dl>
}

export function TuitionDetails({ student, suffix }: { student: Student; suffix: string }) {
  return <FlowPage step={2} back={'/university/tuition' + suffix} kicker={SCHOOL} title="Thông tin học phí" intro="Kiểm tra thông tin sinh viên và các khoản thu của học kỳ.">
    <div className="flow-grid details-grid">
      <section className="panel data-panel">
        <div className="panel-title"><span className="tile-icon"><GraduationCap size={22} /></span><h2>Thông tin sinh viên</h2></div>
        <StudentFacts student={student} />
      </section>
      <section className="panel data-panel">
        <div className="panel-title"><span className="tile-icon"><ReceiptText size={22} /></span><h2>Các khoản thu</h2></div>
        <table className="charges"><thead><tr><th scope="col">Khoản thu</th><th scope="col">Số tiền</th></tr></thead>
          <tbody>{student.charges.map((charge) => <tr key={charge.id}><td>{charge.name}</td><td>{vnd(charge.amount)}</td></tr>)}</tbody>
        </table>
        <div className="total"><span>Tổng số tiền</span><strong>{vnd(total(student))}</strong></div>
        <span className="status"><Clock3 size={15} /> Chưa thanh toán</span>
      </section>
    </div>
    <div className="actions end"><Link className="button primary" to={'/university/payment' + suffix}>Tiếp tục thanh toán <ArrowRight size={18} /></Link></div>
  </FlowPage>
}
