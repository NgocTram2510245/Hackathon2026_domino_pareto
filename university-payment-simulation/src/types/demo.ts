import type students from '../data/students.json'
import type beneficiary from '../data/beneficiaries/trusted-beneficiary.json'

export type Student = (typeof students)[number]
export type Beneficiary = typeof beneficiary
export type Variant = 'matching' | 'mismatched'
export type PortalHost = 'official' | 'unverified'
