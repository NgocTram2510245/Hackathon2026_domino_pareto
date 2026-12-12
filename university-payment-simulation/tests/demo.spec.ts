import { expect, test, type Page } from '@playwright/test'
import jsQR from 'jsqr'
import { createConnection } from 'node:net'
import trusted from '../src/data/beneficiaries/trusted-beneficiary.json' with { type: 'json' }
import mismatched from '../src/data/beneficiaries/mismatched-beneficiary.json' with { type: 'json' }
import { hosts, scenarios } from '../src/scenarios/demo'

const origin = (hostname: string) => `http://${hostname}:5174`

async function openLookup(page: Page) {
  await page.getByRole('link', { name: /Trường Đại học Kỹ thuật Mẫu/ }).click()
  await expect(page.getByRole('heading', { name: 'Tra cứu học phí', exact: true })).toBeVisible()
}

async function lookup(page: Page, id: string) {
  await page.getByLabel('Mã sinh viên (MSSV)').fill(id)
  await page.getByRole('button', { name: 'Tra cứu', exact: true }).click()
}

async function openQr(page: Page) {
  await page.getByRole('link', { name: 'Tiếp tục thanh toán' }).click()
  await page.getByRole('link', { name: /Mã QR/ }).click()
  await expect(page.getByRole('img', { name: 'Mã QR thanh toán học phí thử nghiệm' })).toBeVisible()
}

async function decodeImage(page: Page) {
  const image = page.locator('#payment-qr')
  const pixels = await image.evaluate(async (element: HTMLImageElement) => {
    await element.decode()
    const canvas = document.createElement('canvas')
    canvas.width = element.naturalWidth / 2
    canvas.height = element.naturalHeight / 2
    const context = canvas.getContext('2d')!
    context.imageSmoothingEnabled = false
    context.drawImage(element, 0, 0, canvas.width, canvas.height)
    const { data } = context.getImageData(0, 0, canvas.width, canvas.height)
    return { gray: data.filter((_, index) => index % 4 === 0).join(','), width: canvas.width, height: canvas.height }
  })
  const rgba = new Uint8ClampedArray(pixels.width * pixels.height * 4)
  pixels.gray.split(',').forEach((value, index) => {
    rgba.fill(Number(value), index * 4, index * 4 + 3)
    rgba[index * 4 + 3] = 255
  })
  const decoded = jsQR(rgba, pixels.width, pixels.height)
  expect(decoded).not.toBeNull()
  return decoded!.data
}

function readTlv(payload: string) {
  const fields: Record<string, string> = {}
  for (let cursor = 0; cursor < payload.length;) {
    const tag = payload.slice(cursor, cursor + 2)
    const length = Number(payload.slice(cursor + 2, cursor + 4))
    expect(length).toBeGreaterThan(0)
    fields[tag] = payload.slice(cursor + 4, cursor + 4 + length)
    cursor += 4 + length
  }
  return fields
}

test('T01 fixtures use the synthetic BIN and two distinct recipient identities', () => {
  expect(trusted).toMatchObject({ organizationId: 'university-demo', bankId: 'DEMO_BANK_A', bankBin: '000000', accountNumber: 'TEST-001', accountName: 'UNIVERSITY DEMO' })
  expect(mismatched).toMatchObject({ organizationId: 'university-demo', bankId: 'DEMO_BANK_A', bankBin: '000000', accountNumber: 'TEST-002', accountName: 'DEMO RECIPIENT' })
})

test('T02 lookup validates blank and unknown IDs and exposes loading', async ({ page }) => {
  await page.goto('/university/tuition')
  await page.getByRole('button', { name: 'Tra cứu', exact: true }).click()
  await expect(page.getByText('Vui lòng nhập mã sinh viên thử nghiệm.')).toBeVisible()
  await lookup(page, 'DEMO999')
  await expect(page.getByRole('button', { name: 'Đang tra cứu…' })).toBeDisabled()
  await expect(page.getByText('Không tìm thấy sinh viên trong bộ dữ liệu demo.')).toBeVisible()
  await expect(page.getByLabel('Mã sinh viên (MSSV)')).toHaveValue('')
  await expect(page).toHaveURL(/university\/tuition$/)
})

test('T03 route guards, unknown route, and university search', async ({ page }) => {
  for (const path of ['/university/tuition/details', '/university/payment', '/university/payment/qr']) {
    await page.goto(path)
    await expect(page).toHaveURL(/university\/tuition\?/)
  }
  await page.goto('/missing')
  await expect(page.getByRole('heading', { name: 'Không tìm thấy trang' })).toBeVisible()
  await page.getByRole('link', { name: 'Về trang chủ' }).click()
  const search = page.getByRole('textbox', { name: 'Tìm trường đại học' })
  await search.fill('ky thuat')
  await expect(page.getByRole('link', { name: /Trường Đại học Kỹ thuật Mẫu/ })).toBeVisible()
  await expect(page.getByText('Trường Đại học Kinh tế Mẫu')).toHaveCount(0)
  await search.fill('zzz')
  await expect(page.getByText('Không tìm thấy trường phù hợp.')).toBeVisible()
})

for (const item of scenarios) {
  test(`T0${3 + Number(item.id)} full cross-host flow and QR for scenario ${item.id}`, async ({ page }, testInfo) => {
    const secondStudent = item.id === '2' || item.id === '3'
    const id = secondStudent ? 'DEMO002' : 'DEMO001'
    const amount = secondStudent ? 10800000 : 12500000
    const beneficiary = item.variant === 'matching' ? trusted : mismatched
    await page.goto(origin(hosts.search) + '/demo-control')
    const radio = page.getByRole('radio', { name: new RegExp('Kịch bản ' + item.id) })
    await radio.click()
    await expect(radio).toBeChecked()
    await page.getByLabel('Sinh viên mẫu').selectOption(id)
    await expect(page.getByText(hosts[item.portal], { exact: true })).toBeVisible()
    await page.getByRole('link', { name: 'Quay lại trang tìm kiếm' }).click()
    await expect(page).toHaveURL(new RegExp(hosts.search + ':5174/search'))
    const results = page.getByRole('link', { name: /Kênh .*xác minh/ })
    await expect(results).toHaveCount(2)
    await results.nth(item.portal === 'official' ? 0 : 1).click()
    expect(new URL(page.url()).hostname).toBe(hosts[item.portal])
    await openLookup(page)
    await expect(page.getByPlaceholder(id)).toBeVisible()
    await lookup(page, id)
    await expect(page.getByRole('heading', { name: 'Thông tin học phí' })).toBeVisible()
    await expect(page.getByText(secondStudent ? 'Trần Văn B' : 'Nguyễn Văn A', { exact: true })).toBeVisible()
    await expect(page.getByText(secondStudent ? '10.800.000 ₫' : '12.500.000 ₫').first()).toBeVisible()
    await openQr(page)
    const payload = await decodeImage(page)
    const tags = readTlv(payload)
    const recipient = readTlv(readTlv(tags['38'])['01'])
    expect(recipient).toEqual({ '00': '000000', '01': beneficiary.accountNumber.replaceAll('-', '') })
    expect(tags['59']).toBe(beneficiary.accountName)
    expect(tags['54']).toBe(String(amount))
    expect(readTlv(tags['62'])).toEqual({ '01': 'INV-' + id, '05': 'FEE-' + id + '-001', '08': 'TUITION ' + id })
    expect(readTlv(tags['80'])['03']).toBe(beneficiary.accountNumber)
    expect(readTlv(tags['80'])['00']).toBe('SECURITY SIMULATION')
    await expect(page.getByText('Kết quả mong đợi')).toHaveCount(0)
    await expect(page.getByText(trusted.accountNumber, { exact: true })).toBeVisible()
    await testInfo.attach('qr-payload', { body: payload, contentType: 'text/plain' })
  })
}

test('T08 regeneration changes the decoded reference and reset clears the lookup', async ({ page }) => {
  await page.goto('/?case=1&sample=DEMO002')
  await openLookup(page)
  await page.getByRole('button', { name: 'DEMO002' }).click()
  await page.getByRole('button', { name: 'Tra cứu', exact: true }).click()
  await openQr(page)
  const before = await decodeImage(page)
  await page.getByRole('button', { name: 'Tạo lại QR thử nghiệm' }).click()
  await expect(page.getByText('FEE-DEMO002-002', { exact: true })).toBeVisible()
  expect(readTlv(readTlv(await decodeImage(page))['62'])['05']).toBe('FEE-DEMO002-002')
  expect(readTlv(readTlv(before)['62'])['05']).toBe('FEE-DEMO002-001')
  await page.getByRole('link', { name: 'Quay lại', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Chọn phương thức thanh toán' })).toBeVisible()
  await page.getByRole('link', { name: 'Bảng điều khiển', exact: true }).first().click()
  await page.getByRole('button', { name: 'Đặt lại demo' }).click()
  await expect(page.getByRole('radio', { name: /Kịch bản 4/ })).toBeChecked()
  await expect(page.getByLabel('Sinh viên mẫu')).toHaveValue('DEMO001')
  await expect(page.getByText('Đã đặt lại dữ liệu phiên demo.')).toBeVisible()
  await page.goBack()
  await expect(page.getByRole('heading', { name: 'Tra cứu học phí', exact: true })).toBeVisible()
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
})

test('T09 host allowlist and indexing headers', async ({ request }) => {
  for (const host of Object.values(hosts)) {
    const response = await request.get('/', { headers: { Host: host + ':5174' } })
    expect(response.status()).toBe(200)
    expect(response.headers()['x-robots-tag']).toContain('noindex')
  }
  // HTTP clients may replace Host, so inspect rejected requests over raw sockets.
  for (const host of ['outside.invalid', 'outside.localhost']) {
    const blocked = await new Promise<string>((resolve, reject) => {
      const socket = createConnection(5174, '127.0.0.1')
      socket.setTimeout(5000, () => socket.destroy(new Error('Host check timed out')))
      socket.on('error', reject)
      let output = ''
      socket.on('data', (chunk) => { output += chunk })
      socket.on('end', () => resolve(output))
      socket.on('connect', () => socket.write(`GET / HTTP/1.1\r\nHost: ${host}\r\nConnection: close\r\n\r\n`))
    })
    expect(blocked).toMatch(/^HTTP\/1\.1 403/)
  }
  expect(await (await request.get('/robots.txt')).text()).toContain('Disallow: /')
})

for (const [width, height, id] of [[1920, 1080, '10'], [1366, 768, '11'], [390, 844, '12']] as const) {
  test(`T${id} layout at ${width} × ${height}`, async ({ page }) => {
    const checkOverflow = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await page.setViewportSize({ width, height })
    await page.goto('/')
    await checkOverflow()
    await openLookup(page)
    await checkOverflow()
    await lookup(page, 'DEMO001')
    await openQr(page)
    await checkOverflow()
    const image = page.locator('#payment-qr')
    await expect(image).toBeVisible()
    expect(await image.evaluate((element: HTMLImageElement) => element.decode().then(() => element.naturalWidth))).toBeGreaterThan(0)
  })
}
