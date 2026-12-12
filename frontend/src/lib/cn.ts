/** Склейка классов Tailwind с пропуском пустых значений. */
export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(' ')
}
