import { ArrowLeft, ArrowRight, ArrowUpRight, FlaskConical, Globe, RotateCcw, Search } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import students from '../data/students.json' with { type: 'json' }
import { defaultScenario, defaultStudent, handoff, hosts, scenarios, setupSuffix, type Scenario } from '../scenarios/demo'
import { vnd, total } from '../utils/payment'

const searchResults = [
  { key: 'official', name: 'Cổng Học Phí · Kênh đã xác minh', description: 'Tra cứu học phí và xem hướng dẫn thanh toán của Trường Đại học Kỹ thuật Mẫu.' },
  { key: 'unverified', name: 'Cổng Học Phí · Kênh chưa xác minh', description: 'Kết quả tìm kiếm mô phỏng dùng để kiểm tra tên miền ngoài danh sách đã xác minh.' },
] as const

export function SearchPage({ scenario, sample }: { scenario: Scenario; sample: string }) {
  const [draft, setDraft] = useState('đóng học phí đại học')
  const [query, setQuery] = useState(draft)
  return <section className="wrap narrow standalone">
    <p className="eyebrow"><Globe size={16} /> TÌM KIẾM MÔ PHỎNG</p>
    <h1>Tìm cổng thanh toán học phí</h1>
    <form className="search-form" onSubmit={(event) => { event.preventDefault(); setQuery(draft.trim() || 'đóng học phí đại học') }}>
      <label className="search-field"><Search size={20} /><input value={draft} onChange={(event) => setDraft(event.target.value)} aria-label="Từ khóa tìm kiếm mô phỏng" maxLength={100} /></label>
      <button className="button primary" type="submit">Tìm kiếm</button>
    </form>
    <h2 className="results-title">Kết quả cho “{query}”</h2>
    <ul className="result-list">
      {searchResults.map((result) => <li className="panel result" key={result.key}>
        <span className="tile-icon"><Globe size={22} /></span>
        <div><p className="host">{hosts[result.key]}</p>
          <h3><a href={handoff(hosts[result.key], '/', scenario, sample)}>{result.name} <ArrowUpRight size={17} /></a></h3>
          <p>{result.description}</p></div>
      </li>)}
    </ul>
    <p className="muted">Trang tìm kiếm sử dụng hai kết quả cố định trong môi trường demo.</p>
  </section>
}

export function ControlPage({ scenario, sample, reset }: { scenario: Scenario; sample: string; reset: () => void }) {
  const navigate = useNavigate()
  const [notice, setNotice] = useState('')
  const update = (next: Scenario, nextSample: string) => {
    reset()
    setNotice('')
    navigate('/demo-control' + setupSuffix(next, nextSample), { replace: true })
  }
  return <section className="wrap narrow standalone">
    <p className="eyebrow"><FlaskConical size={16} /> THIẾT LẬP DEMO</p>
    <h1>Bảng điều khiển demo</h1>
    <p className="lede">Chọn kịch bản và sinh viên mẫu trước khi mở trang tìm kiếm.</p>
    <div className="control-grid">
      <fieldset className="panel"><legend>Kịch bản kiểm thử</legend>
        {scenarios.map((item) => <label className="radio-option" key={item.id}>
          <input type="radio" name="scenario" checked={scenario.id === item.id} onChange={() => update(item, sample)} />
          <span><strong>Kịch bản {item.id}</strong><small>{item.label}</small></span>
        </label>)}
      </fieldset>
      <div className="panel control-detail">
        <label htmlFor="sample"><strong>Sinh viên mẫu</strong></label>
        <select id="sample" value={sample} onChange={(event) => update(scenario, event.target.value)}>
          {students.map((student) => <option key={student.id} value={student.id}>{student.id} · {student.name}</option>)}
        </select>
        <p className="muted">{vnd(total(students.find(({ id }) => id === sample)!))}</p>
        <h2>Kết quả mong đợi</h2>
        <dl className="facts">
          <div><dt>Tên miền cần mở</dt><dd>{hosts[scenario.portal]}</dd></div>
          <div><dt>Lớp 1 · Tên miền</dt><dd>{scenario.portal === 'official' ? 'Đã xác minh' : 'Chưa xác minh'}</dd></div>
          <div><dt>Lớp 2 · Thụ hưởng</dt><dd>{scenario.variant === 'matching' ? 'Khớp tài khoản và tên thụ hưởng' : 'Lệch số tài khoản và tên thụ hưởng'}</dd></div>
        </dl>
      </div>
    </div>
    <div className="actions">
      <a className="button primary" href={handoff(hosts.search, '/search', scenario, sample)}>Quay lại trang tìm kiếm <ArrowRight size={17} /></a>
      <button className="button secondary" type="button" onClick={() => { update(defaultScenario, defaultStudent); setNotice('Đã đặt lại dữ liệu phiên demo.') }}><RotateCcw size={16} /> Đặt lại demo</button>
    </div>
    <p className="muted" role="status">{notice}</p>
    <a className="back-link" href={handoff(window.location.hostname, '/', scenario, sample)}><ArrowLeft size={16} /> Mở cổng tại hostname hiện tại</a>
  </section>
}
