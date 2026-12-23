import type { SalaryOut } from './api/types.ts'

const DATE_FORMAT = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium' })
const DATE_TIME_FORMAT = new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'medium',
  timeStyle: 'short',
})
const AMOUNT_FORMAT = new Intl.NumberFormat('en-GB')

export function formatSalary(salaries: SalaryOut[]): string {
  if (salaries.length === 0) {
    return 'No salary'
  }
  return salaries.map(formatOneSalary).join('; ')
}

export function formatDate(value: string): string {
  return DATE_FORMAT.format(new Date(value))
}

export function formatDateTime(value: string): string {
  return DATE_TIME_FORMAT.format(new Date(value))
}

function formatOneSalary(salary: SalaryOut): string {
  const min = salary.min_pln_month
  const max = salary.max_pln_month
  if (min === null && max === null) {
    return `${salary.contract}: salary hidden`
  }
  if (min !== null && max !== null) {
    return `${salary.contract} ${formatAmount(min)}–${formatAmount(max)} PLN/month`
  }
  if (min !== null) {
    return `${salary.contract} from ${formatAmount(min)} PLN/month`
  }
  return `${salary.contract} up to ${formatAmount(max as number)} PLN/month`
}

function formatAmount(amount: number): string {
  return AMOUNT_FORMAT.format(amount)
}
