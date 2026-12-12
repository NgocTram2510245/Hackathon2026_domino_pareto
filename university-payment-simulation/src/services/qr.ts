import QRCode from 'qrcode'
import trusted from '../data/beneficiaries/trusted-beneficiary.json' with { type: 'json' }
import mismatched from '../data/beneficiaries/mismatched-beneficiary.json' with { type: 'json' }
import type { Student, Variant } from '../types/demo'
import { paymentReferences, total } from '../utils/payment'

export { trusted }

const beneficiaries = { matching: trusted, mismatched }

function tlv(tag: string, value: string) {
  return tag + String(value.length).padStart(2, '0') + value
}

function checksum(body: string) {
  let crc = 0xffff
  for (const byte of new TextEncoder().encode(body)) {
    crc ^= byte << 8
    for (let bit = 0; bit < 8; bit += 1) {
      crc = ((crc << 1) ^ (crc & 0x8000 ? 0x1021 : 0)) & 0xffff
    }
  }
  return crc.toString(16).toUpperCase().padStart(4, '0')
}

export function demoPayment(student: Student, variant: Variant, revision: number) {
  const beneficiary = beneficiaries[variant]
  const { invoice, reference, description } = paymentReferences(student, revision)
  const amount = total(student)
  const account = beneficiary.accountNumber.replaceAll('-', '')
  const recipient = tlv('00', beneficiary.bankBin) + tlv('01', account)
  const network = tlv('00', 'A000000727') + tlv('01', recipient) + tlv('02', 'QRIBFTTA')
  const details = tlv('01', invoice) + tlv('05', reference) + tlv('08', description)
  const mock = tlv('00', 'SECURITY SIMULATION') + tlv('01', beneficiary.organizationId)
    + tlv('02', beneficiary.bankId) + tlv('03', beneficiary.accountNumber)
  const body = '000201010212' + tlv('38', network) + '5303704' + tlv('54', String(amount))
    + '5802VN' + tlv('59', beneficiary.accountName) + tlv('62', details) + tlv('80', mock) + '6304'

  return { beneficiary, amount, invoice, reference, description, payload: body + checksum(body) }
}

export function encodeQr(payload: string) {
  return QRCode.toDataURL(payload, { margin: 4, scale: 8, errorCorrectionLevel: 'M' })
}
