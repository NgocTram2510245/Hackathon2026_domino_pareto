import hosts from '../data/hosts.json' with { type: 'json' }
import students from '../data/students.json' with { type: 'json' }
import type { PortalHost, Variant } from '../types/demo'

export const scenarios = [
  { id: '1', portal: 'official', variant: 'matching', label: 'Tên miền đã xác minh · Thụ hưởng khớp' },
  { id: '2', portal: 'unverified', variant: 'matching', label: 'Tên miền chưa xác minh · Thụ hưởng khớp' },
  { id: '3', portal: 'official', variant: 'mismatched', label: 'Tên miền đã xác minh · Thụ hưởng lệch' },
  { id: '4', portal: 'unverified', variant: 'mismatched', label: 'Tên miền chưa xác minh · Thụ hưởng lệch' },
] as const satisfies ReadonlyArray<{ id: string; portal: PortalHost; variant: Variant; label: string }>

export const defaultScenario = scenarios[3]
export const defaultStudent = students[0].id
export type Scenario = (typeof scenarios)[number]
export { hosts }

export function readSetup(search: string) {
  const params = new URLSearchParams(search)
  return {
    scenario: scenarios.find(({ id }) => id === params.get('case')) ?? defaultScenario,
    sample: students.find(({ id }) => id === params.get('sample'))?.id ?? defaultStudent,
  }
}

export function handoff(host: string, path: string, scenario: Scenario, sample: string) {
  const url = new URL(path, window.location.origin)
  url.hostname = host
  url.search = setupSuffix(scenario, sample)
  return url.href
}

export function setupSuffix(scenario: Scenario, sample: string) {
  return '?' + new URLSearchParams({ case: scenario.id, sample }).toString()
}
