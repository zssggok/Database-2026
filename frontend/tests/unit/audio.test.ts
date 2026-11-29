import { it, expect } from 'vitest'
import { createClient } from '../../src/api/client'
import { createMockTransport } from '../../src/mocks/transport'
import type { StorageLike } from '../../src/mocks/api'

function storage(): StorageLike {
  const data = new Map<string, string>()
  return {
    getItem: (k) => data.get(k) ?? null,
    setItem: (k, v) => {
      data.set(k, v)
    },
    removeItem: (k) => {
      data.delete(k)
    },
  }
}
function wave() {
  const bytes = new Uint8Array(4044),
    view = new DataView(bytes.buffer)
  const text = (offset: number, s: string) => bytes.set(new TextEncoder().encode(s), offset)
  text(0, 'RIFF')
  view.setUint32(4, 4036, true)
  text(8, 'WAVEfmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, 1, true)
  view.setUint32(24, 1000, true)
  view.setUint32(28, 2000, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  text(36, 'data')
  view.setUint32(40, 4000, true)
  return new File([bytes.buffer], 'test.wav', { type: 'audio/wav' })
}
it('模拟上传从音频读取时长并计算哈希，重复上传返回409', async () => {
  const mock = createMockTransport(storage(), 0),
    client = createClient(mock.fetcher)
  await client.request('/auth/login', {
    method: 'POST',
    body: { username: 'linjian', password: 'demo1234' },
  })
  const make = () => {
    const f = new FormData()
    f.append('audio', wave())
    f.append('name', '二秒音频')
    f.append('artist_ids', '[]')
    f.append('tag_ids', '[]')
    return f
  }
  const result = await client.request<{
    track: { duration_seconds: number; status: string; preview_url: string }
  }>('/tracks', { method: 'POST', body: make() })
  expect(result.track.duration_seconds).toBe(2)
  expect(result.track.status).toBe('pending')
  expect(result.track.preview_url).toMatch(/^\/api\/v1\/me\/tracks\/\d+\/audio$/)
  await expect(client.request('/tracks', { method: 'POST', body: make() })).rejects.toMatchObject({
    status: 409,
    code: 'AUDIO_EXISTS',
  })
})
it('上传拒绝伪装WAV、未知格式和不可信客户端时长', async () => {
  const mock = createMockTransport(storage(), 0),
    client = createClient(mock.fetcher)
  await client.request('/auth/login', {
    method: 'POST',
    body: { username: 'linjian', password: 'demo1234' },
  })
  const make = (file: File) => {
    const f = new FormData()
    f.append('audio', file)
    f.append('name', '音频')
    f.append('artist_ids', '[]')
    f.append('tag_ids', '[]')
    return f
  }
  await expect(
    client.request('/tracks', { method: 'POST', body: make(new File(['not audio'], 'fake.wav')) }),
  ).rejects.toMatchObject({ status: 400, code: 'VALIDATION_ERROR' })
  await expect(
    client.request('/tracks', { method: 'POST', body: make(new File(['bytes'], 'fake.ogg')) }),
  ).rejects.toMatchObject({ status: 415, code: 'UNSUPPORTED_MEDIA_TYPE' })
  const form = make(wave())
  form.append('duration_seconds', '999')
  await expect(client.request('/tracks', { method: 'POST', body: form })).rejects.toMatchObject({
    status: 400,
    code: 'VALIDATION_ERROR',
  })
})
it('获取CSRF时的网络失败也转换为可读错误，写操作不会发出', async () => {
  let writes = 0
  const client = createClient(async (input) => {
    if (!String(input).endsWith('csrf')) writes++
    throw new TypeError('network')
  })
  await expect(client.request('/tracks', { method: 'POST', body: {} })).rejects.toMatchObject({
    code: 'NETWORK_ERROR',
  })
  expect(writes).toBe(0)
})
