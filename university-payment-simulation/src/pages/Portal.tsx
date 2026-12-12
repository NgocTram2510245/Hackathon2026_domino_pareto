import { useState } from 'react'
import { ArrowDown, ArrowRight, BookOpen, Building2, GraduationCap, Landmark, Library, ReceiptText, Search, Wallet, Wrench } from 'lucide-react'
import { Link } from 'react-router-dom'

const schools = [
  { name: 'Trường Đại học Kỹ thuật Mẫu', code: 'KTM', caption: 'Tra cứu học phí theo mã sinh viên', icon: Wrench, tone: 'green', enabled: true },
  { name: 'Trường Đại học Kinh tế Mẫu', code: 'KTM-KT', caption: 'Học phí và các khoản thu', icon: Landmark, tone: 'gold' },
  { name: 'Trường Đại học Khoa học Mẫu', code: 'KHM', caption: 'Học phí và các khoản thu', icon: Library, tone: 'purple' },
]
const services = [
  { name: 'Học phí đại học', detail: 'Tra cứu và xem các khoản học phí', icon: GraduationCap, enabled: true },
  { name: 'Lệ phí tuyển sinh', detail: 'Dành cho thí sinh', icon: ReceiptText },
  { name: 'Phí ký túc xá', detail: 'Dành cho sinh viên nội trú', icon: Building2 },
  { name: 'Các khoản thu khác', detail: 'Dịch vụ và tiện ích sinh viên', icon: Wallet },
]

function searchable(value: string) {
  return value.toLocaleLowerCase('vi').normalize('NFD').replace(/\p{Diacritic}/gu, '').replaceAll('đ', 'd')
}

export default function Portal({ suffix }: { suffix: string }) {
  const [query, setQuery] = useState('')
  const results = schools.filter((school) => searchable(school.name + ' ' + school.code).includes(searchable(query.trim())))
  return <div className="wrap portal">
    <section className="hero">
      <div className="hero-content">
        <p className="eyebrow"><GraduationCap size={17} /> DỊCH VỤ GIÁO DỤC</p>
        <h1>Tra cứu và thanh toán<br />học phí trực tuyến</h1>
        <p>Chọn trường, tra cứu học phí theo mã sinh viên và xem hướng dẫn thanh toán bằng mã QR.</p>
        <a className="button light" href="#truong">Chọn trường đại học <ArrowDown size={17} /></a>
      </div>
      <div className="hero-visual" aria-hidden="true">
        <div className="orbit orbit-large" /><div className="orbit orbit-small" />
        <span className="hero-tile tile-back"><BookOpen size={45} strokeWidth={1.4} /></span>
        <span className="hero-tile tile-front"><GraduationCap size={90} strokeWidth={1.25} /></span>
        <span className="spark spark-one">✦</span><span className="spark spark-two">✦</span>
      </div>
    </section>
    <section className="portal-section" aria-labelledby="services-title">
      <h2 id="services-title">Dịch vụ thanh toán</h2>
      <div className="service-grid">
        {services.map(({ name, detail, icon: Icon, enabled }) => {
          const content = <><span className="tile-icon"><Icon size={22} /></span><span><strong>{name}</strong><small>{detail}</small></span></>
          return enabled
            ? <a href="#truong" className="service-card interactive" key={name}>{content}<ArrowRight size={17} className="card-arrow" /></a>
            : <div className="service-card unavailable" key={name}>{content}<small className="availability">Chưa mở</small></div>
        })}
      </div>
    </section>
    <section id="truong" className="portal-section">
      <div className="section-heading"><div><h2>Chọn trường đại học</h2><p>Chọn trường để bắt đầu tra cứu học phí.</p></div>
        <label className="search-field"><Search size={19} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Nhập tên hoặc mã trường" aria-label="Tìm trường đại học" /></label>
      </div>
      {results.length === 0 && <p role="status" className="panel empty">Không tìm thấy trường phù hợp.</p>}
      <div className="school-grid">
        {results.map(({ name, code, caption, icon: Icon, tone, enabled }) => {
          const content = <><span className={'tile-icon ' + tone}><Icon size={24} /></span>
            <span className="school-copy"><small>{code}</small><strong>{name}</strong><span>{caption}</span></span></>
          return enabled
            ? <Link className="school-card interactive" to={'/university/tuition' + suffix} key={code}>{content}<ArrowRight size={17} className="card-arrow" /></Link>
            : <div className="school-card unavailable" key={code}>{content}<small className="availability">Chưa mở</small></div>
        })}
      </div>
    </section>
  </div>
}
