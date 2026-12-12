/**
 * Деньги приходят из API строками Decimal («1250.50»). На фронте их не превращаем в float:
 * считаем в копейках (bigint), форматируем строкой. Так «3 × 40,10» — ровно 120,30.
 */

const NBSP = ' '
const MONEY_RE = /^(-)?(\d+)(?:\.(\d{1,2}))?$/

export function toKopecks(value: string): bigint {
  const match = MONEY_RE.exec(value.trim())
  if (!match) throw new Error(`Некорректная сумма: ${value}`)
  const [, sign, int, frac = ''] = match
  const kopecks = BigInt(int) * 100n + BigInt(frac.padEnd(2, '0'))
  return sign ? -kopecks : kopecks
}

function groupThousands(digits: string): string {
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP)
}

/** 125050n → «1 250,50 ₽»; signed: «+1 250,50 ₽». Минус — типографский «−». */
export function formatKopecks(kopecks: bigint, { signed = false } = {}): string {
  const negative = kopecks < 0n
  const abs = negative ? -kopecks : kopecks
  const sign = negative ? '−' : signed && abs > 0n ? '+' : ''
  const frac = (abs % 100n).toString().padStart(2, '0')
  return `${sign}${groupThousands((abs / 100n).toString())},${frac}${NBSP}₽`
}

export function formatMoney(value: string, options?: { signed?: boolean }): string {
  return formatKopecks(toKopecks(value), options)
}

export function multiplyMoney(price: string, qty: number): bigint {
  return toKopecks(price) * BigInt(qty)
}

/** Себестоимость единицы приходит с 4 знаками («24.3478»): показываем как есть, без округления. */
export function formatUnitCost(value: string): string {
  const [int, frac = ''] = value.split('.')
  const trimmed = frac.replace(/0+$/, '').padEnd(2, '0')
  return `${groupThousands(int)},${trimmed}${NBSP}₽`
}

/** Ввод суммы пользователем: «1500», «1500,5», «1500.50» → «1500.50» или null, если некорректно. */
export function parseMoneyInput(input: string): string | null {
  const normalized = input.trim().replace(/\s/g, '').replace(',', '.')
  if (!/^\d+(\.\d{1,2})?$/.test(normalized)) return null
  const [int, frac = ''] = normalized.split('.')
  const value = `${BigInt(int).toString()}.${frac.padEnd(2, '0')}`
  return toKopecks(value) > 0n ? value : null
}
