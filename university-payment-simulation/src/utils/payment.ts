import type { Student } from '../types/demo'

const currency = new Intl.NumberFormat('vi-VN')

export function vnd(amount: number) {
  return `${currency.format(amount)} ₫`
}

export function total(student: Student) {
  return student.charges.reduce((amount, charge) => amount + charge.amount, 0)
}

export function paymentReferences(student: Student, revision: number) {
  return {
    invoice: `INV-${student.id}`,
    reference: `FEE-${student.id}-${String(revision).padStart(3, '0')}`,
    description: `TUITION ${student.id}`,
  }
}
