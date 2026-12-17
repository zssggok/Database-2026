import { HttpError } from '../api/client'
import type { Artwork } from '../types'
export const artworkAmbient: Record<Artwork, [string, string]> = {
  cloud: ['#60a5fa', '#a5b4fc'],
  ocean: ['#06b6d4', '#3b82f6'],
  moon: ['#6366f1', '#312e81'],
  mountain: ['#10b981', '#0ea5e9'],
  sun: ['#f59e0b', '#fb7185'],
  city: ['#8b5cf6', '#38bdf8'],
}
export function trackCover(track?: { id: number; albumId: number | null } | null) {
  return track?.albumId ? `album:${track.albumId}` : track ? `track:${track.id}` : undefined
}

export function coverHue(seed: string) {
  const [namespace, identifier] = seed.split(':')
  let hash = 2166136261
  for (const character of namespace ?? '') hash = Math.imul(hash ^ character.charCodeAt(0), 16777619)
  return ((hash >>> 0) % 360 + (Number(identifier) || 0) * 137.508) % 360
}

export function ambientStyle(variant?: Artwork, seed?: string) {
  const hue = seed ? coverHue(seed) : undefined
  const [a, b] = hue === undefined
    ? artworkAmbient[variant || 'cloud']
    : [`hsl(${hue} 70% 64%)`, `hsl(${(hue + 48) % 360} 64% 54%)`]
  return { '--ambient-a': a, '--ambient-b': b } as Record<string, string>
}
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
