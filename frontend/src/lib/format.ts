import { HttpError } from '../api/client'
export function duration(seconds: number) {
  if (!Number.isFinite(seconds) || seconds < 0) return '00:00'
  const n = Math.floor(seconds)
  return `${Math.floor(n / 60)
    .toString()
    .padStart(2, '0')}:${(n % 60).toString().padStart(2, '0')}`
}
export const statusNames = {
  pending: '待审核',
  approved: '已通过',
  rejected: '已拒绝',
  offline: '已下架',
}
export const date = (value: string) =>
  new Intl.DateTimeFormat('zh-CN', { month: '2-digit', day: '2-digit' }).format(new Date(value))
export const errorMessage = (error: unknown) =>
  error instanceof HttpError && error.errors.length
    ? `${error.message}：${error.errors.map((e) => e.message).join('；')}`
    : error instanceof Error
      ? error.message
      : '操作未完成，请稍后重试'
