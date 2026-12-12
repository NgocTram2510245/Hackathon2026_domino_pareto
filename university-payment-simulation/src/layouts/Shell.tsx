import { ArrowUpRight, FlaskConical, GraduationCap, Headphones, Settings2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { ReactNode } from 'react'
import { handoff, hosts, setupSuffix, type Scenario } from '../scenarios/demo'

export default function Shell({ scenario, sample, children }: { scenario: Scenario; sample: string; children: ReactNode }) {
  const suffix = setupSuffix(scenario, sample)
  return <>
    <a className="skip-link" href="#main">Đến nội dung chính</a>
    <div className="simulation"><div className="wrap simulation-inner">
      <span><FlaskConical size={14} /> SECURITY SIMULATION</span>
      <span>Dữ liệu giả lập · Chỉ dùng để kiểm thử</span>
      <Link to={'/demo-control' + suffix}><Settings2 size={14} /> Bảng điều khiển</Link>
    </div></div>
    <header className="masthead"><div className="wrap header-inner">
      <Link className="brand" to={'/' + suffix} aria-label="Cổng Học Phí, trang chủ">
        <span className="brand-symbol"><GraduationCap size={25} /></span>
        <span>Cổng Học Phí<small>Cổng dịch vụ giáo dục</small></span>
      </Link>
      <nav aria-label="Điều hướng chính">
        <Link to={'/' + suffix}>Trang chủ</Link>
        <Link to={'/' + suffix + '#truong'}>Trường đại học</Link>
        <a href="#ho-tro">Hỗ trợ</a>
      </nav>
      <a className="button secondary compact header-action" href={handoff(hosts.search, '/search', scenario, sample)}>Tìm kiếm mô phỏng <ArrowUpRight size={15} /></a>
    </div></header>
    <main id="main" tabIndex={-1}>{children}</main>
    <footer id="ho-tro"><div className="wrap footer-inner">
      <div className="footer-brand"><GraduationCap size={24} /><div><strong>Cổng Học Phí</strong><p>Môi trường kiểm thử của Domino Pareto</p></div></div>
      <div className="footer-help"><Headphones size={21} /><div><strong>Hỗ trợ mô phỏng</strong><p>hotro@university.test</p></div></div>
      <Link to={'/demo-control' + suffix}>Bảng điều khiển <ArrowUpRight size={14} /></Link>
    </div><div className="wrap footer-note">Dữ liệu học phí và thông tin thụ hưởng đều là dữ liệu thử nghiệm.</div></footer>
  </>
}
