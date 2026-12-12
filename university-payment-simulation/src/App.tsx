import { useEffect, useState } from 'react'
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import Shell from './layouts/Shell'
import { ControlPage, SearchPage } from './pages/Demo'
import { PaymentMethod, PaymentQr } from './pages/Payment'
import Portal from './pages/Portal'
import { Lookup, TuitionDetails } from './pages/Tuition'
import { readSetup, setupSuffix, type Scenario } from './scenarios/demo'
import type { Student } from './types/demo'

function Session({ scenario, sample }: { scenario: Scenario; sample: string }) {
  const [lookup, setLookup] = useState<{ setup: string; student: Student }>()
  const navigate = useNavigate()
  const suffix = setupSuffix(scenario, sample)
  const student = lookup?.setup === suffix ? lookup.student : undefined
  const clear = () => setLookup(undefined)
  const unstarted = <Navigate to={'/university/tuition' + suffix} replace />

  return <Shell scenario={scenario} sample={sample}>
    <Routes>
      <Route path="/" element={<Portal suffix={suffix} />} />
      <Route path="/search" element={<SearchPage scenario={scenario} sample={sample} />} />
      <Route path="/demo-control" element={<ControlPage scenario={scenario} sample={sample} reset={clear} />} />
      <Route path="/university/tuition" element={<Lookup suffix={suffix} sample={sample} onStart={clear}
        onFound={(found) => { setLookup({ setup: suffix, student: found }); navigate('/university/tuition/details' + suffix) }} />} />
      <Route path="/university/tuition/details" element={student ? <TuitionDetails suffix={suffix} student={student} /> : unstarted} />
      <Route path="/university/payment" element={student ? <PaymentMethod suffix={suffix} student={student} /> : unstarted} />
      <Route path="/university/payment/qr" element={student ? <PaymentQr suffix={suffix} student={student} variant={scenario.variant} /> : unstarted} />
      <Route path="*" element={<section className="wrap narrow standalone"><h1>Không tìm thấy trang</h1><Link className="button primary" to={'/' + suffix}>Về trang chủ</Link></section>} />
    </Routes>
  </Shell>
}

export default function App() {
  const { pathname, search, hash } = useLocation()
  const { scenario, sample } = readSetup(search)
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView()
    else window.scrollTo(0, 0)
  }, [pathname, hash])

  return <Session scenario={scenario} sample={sample} />
}
