import { describe, it, expect, beforeEach, vi } from 'vitest'
import { createClient, HttpError, uploadWithProgress } from '../../src/api/client'
import { createMockTransport } from '../../src/mocks/transport'
import { createMockApi, DATA_KEY, type StorageLike } from '../../src/mocks/api'
class MemoryStorage implements StorageLike {
  data = new Map<string, string>()
  getItem(k: string) {
    return this.data.get(k) ?? null
  }
  setItem(k: string, v: string) {
    this.data.set(k, v)
  }
  removeItem(k: string) {
    this.data.delete(k)
  }
}
let storage: MemoryStorage,
  transport: ReturnType<typeof createMockTransport>,
  client: ReturnType<typeof createClient>
beforeEach(() => {
  storage = new MemoryStorage()
  transport = createMockTransport(storage, 0)
  client = createClient(transport.fetcher)
})
const login = (name = 'linjian') =>
  client.request('/auth/login', { method: 'POST', body: { username: name, password: 'demo1234' } })
describe('HTTP 契约与权限场景', () => {
  it('上报音频上传进度，并保留凭据、CSRF 和服务器错误', async () => {
    const progress = vi.fn()
    const headers = new Headers()
    const form = new FormData()
    form.append('audio', new Blob(['demo']), 'demo.wav')
    class UploadRequest {
      upload: { onprogress?: (event: ProgressEvent) => void } = {}
      onload?: () => void
      withCredentials = false
      status = 409
      responseText = JSON.stringify({
        code: 'DUPLICATE_AUDIO',
        message: '音频已存在',
        data: null,
        errors: [],
      })
      open(method: string, url: string) {
        expect([method, url]).toEqual(['POST', '/api/v1/tracks'])
      }
      setRequestHeader(name: string, value: string) {
        headers.set(name, value)
      }
      getResponseHeader() {
        return 'application/json'
      }
      send(body: FormData) {
        expect(body).toBe(form)
        expect(this.withCredentials).toBe(true)
        this.upload.onprogress?.({ lengthComputable: true, loaded: 50, total: 100 } as ProgressEvent)
        this.onload?.()
      }
    }
    vi.stubGlobal('XMLHttpRequest', UploadRequest)
    try {
      const http = createClient(transport.fetcher, '/api/v1', undefined, uploadWithProgress)
      await expect(
        http.request('/tracks', { method: 'POST', body: form, onUploadProgress: progress }),
      ).rejects.toMatchObject({ status: 409, code: 'DUPLICATE_AUDIO' })
      expect(progress).toHaveBeenCalledWith(50)
      expect(headers.get('X-CSRFToken')).toBeTruthy()
      expect(headers.has('Content-Type')).toBe(false)
    } finally {
      vi.unstubAllGlobals()
    }
  })
  it('游客 /me 是 401，不会把空用户冒充成功', async () => {
    await expect(client.request('/me')).rejects.toMatchObject({
      status: 401,
      code: 'AUTH_REQUIRED',
    })
  })
  it('真实状态码、统一五字段包装、分页与公开状态一致', async () => {
    const response = await transport.fetcher('/api/v1/tracks?page=1&page_size=2')
    expect(response.status).toBe(200)
    const body = await response.json()
    expect(Object.keys(body).sort()).toEqual(
      ['code', 'message', 'data', 'errors', 'request_id'].sort(),
    )
    expect(body.data.pagination).toEqual({ page: 1, page_size: 2, total: 9, total_pages: 5 })
    expect(body.data.items.every((t: { status: string }) => t.status === 'approved')).toBe(true)
    expect(body.data.items[0]).toHaveProperty('duration_seconds')
    expect(body.data.items[0]).not.toHaveProperty('track_audio_path')
  })
  it('分页非法、未知查询参数返回 400；越页保留总数', async () => {
    await expect(client.request('/tracks?page=0')).rejects.toMatchObject({
      status: 400,
      code: 'VALIDATION_ERROR',
    })
    await expect(client.request('/tracks?sort=anything')).rejects.toMatchObject({ status: 400 })
    const data = await client.request<{ items: unknown[]; pagination: { total: number } }>(
      '/tracks?page=99',
    )
    expect(data.items).toEqual([])
    expect(data.pagination.total).toBe(9)
  })
  it('私有歌单读不到时返回 404，而不是空列表', async () => {
    await expect(client.request('/playlists/4')).rejects.toMatchObject({
      status: 404,
      code: 'NOT_FOUND',
    })
    await expect(client.request('/playlists/4/tracks')).rejects.toMatchObject({ status: 404 })
    await login()
    expect(await client.request('/playlists/4')).toHaveProperty('playlist.can_edit', true)
  })
  it('管理员可查看他人私有歌单，但不能编辑其内容', async () => {
    await login('admin')
    expect(await client.request('/playlists/4')).toHaveProperty('playlist.can_edit', false)
    await expect(
      client.request('/playlists/4/tracks', { method: 'POST', body: { track_id: 2 } }),
    ).rejects.toMatchObject({ status: 403, code: 'PERMISSION_DENIED' })
  })
  it('注册返回 201 但不自动登录；密码不以明文存储', async () => {
    const data = await client.request('/auth/register', {
      method: 'POST',
      body: {
        username: '新用户',
        email: 'new@example.test',
        password: 'example123',
        nickname: null,
      },
    })
    expect(data).toHaveProperty('user.username', '新用户')
    await expect(client.request('/me')).rejects.toMatchObject({ status: 401 })
    expect(storage.getItem(DATA_KEY)).not.toContain('example123')
    await client.request('/auth/login', {
      method: 'POST',
      body: { username: '新用户', password: 'example123' },
    })
    expect(await client.request('/me')).toHaveProperty('user.username', '新用户')
  })
  it('登录失败保持在 INVALID_CREDENTIALS，不伪装为会话过期', async () => {
    await expect(
      client.request('/auth/login', {
        method: 'POST',
        body: { username: 'linjian', password: 'wrongpass' },
      }),
    ).rejects.toMatchObject({ status: 401, code: 'INVALID_CREDENTIALS' })
  })
  it('收藏 PUT 幂等，歌单私有化后隐藏收藏，取消仍幂等', async () => {
    await login()
    await client.request('/playlists/2/favorite', { method: 'PUT' })
    await client.request('/playlists/2/favorite', { method: 'PUT' })
    const db = JSON.parse(storage.getItem(DATA_KEY)!)
    expect(
      db.favorites.filter(
        (f: { userId: number; playlistId: number }) => f.userId === 1 && f.playlistId === 2,
      ),
    ).toHaveLength(1)
    db.playlists.find((p: { id: number }) => p.id === 2).isPublic = false
    storage.setItem(DATA_KEY, JSON.stringify(db))
    const favorites = await client.request<{ items: { playlist: { id: number } }[] }>(
      '/me/favorites',
    )
    expect(favorites.items.some((f) => f.playlist.id === 2)).toBe(false)
    await client.request('/playlists/2/favorite', { method: 'DELETE' })
    await client.request('/playlists/2/favorite', { method: 'DELETE' })
  })
  it('重复添加歌曲返回明确冲突码，排序后重新读取位置', async () => {
    await login()
    await expect(
      client.request('/playlists/4/tracks', { method: 'POST', body: { track_id: 1 } }),
    ).rejects.toMatchObject({ status: 409, code: 'TRACK_ALREADY_IN_PLAYLIST' })
    await client.request('/playlists/4/tracks/swap', {
      method: 'POST',
      body: { track_a_id: 4, track_b_id: 1 },
    })
    const data = await client.request<{ items: { track: { id: number } }[] }>('/playlists/4/tracks')
    expect(data.items.map((e) => e.track.id)).toEqual([1, 4])
  })
  it('编辑元信息使已通过音乐重新待审，公开详情随后返回404', async () => {
    await login()
    await client.request('/tracks/1', {
      method: 'PUT',
      body: { name: '重新提交', album_id: null, artist_ids: [], tag_ids: [] },
    })
    await expect(client.request('/tracks/1')).rejects.toMatchObject({ status: 404 })
    expect(await client.request('/me/tracks/1')).toHaveProperty('track.status', 'pending')
    expect(await client.request('/me/tracks/1')).toHaveProperty('track.review', null)
  })
  it('评论长度、作者权限和注销作者引用符合规范', async () => {
    await login()
    await expect(
      client.request('/tracks/1/comments', { method: 'POST', body: { content: '   ' } }),
    ).rejects.toMatchObject({ status: 400 })
    await expect(client.request('/comments/1', { method: 'DELETE' })).rejects.toMatchObject({
      status: 403,
    })
    const data = await client.request<{ items: { author: { id: null; display_name: string } }[] }>(
      '/tracks/2/comments',
    )
    expect(data.items[0]?.author).toEqual({ id: null, display_name: '该用户已注销' })
  })
  it('普通用户不能访问管理数据', async () => {
    await login()
    await expect(client.request('/admin/tracks')).rejects.toMatchObject({ status: 403 })
  })
  it('未知写字段拒绝，不接受客户端 actor', async () => {
    await expect(
      client.request('/auth/register', {
        method: 'POST',
        body: { username: 'test', email: 't@example.test', password: 'example123', role: 'admin' },
      }),
    ).rejects.toMatchObject({ status: 400, code: 'VALIDATION_ERROR' })
  })
  it('未带CSRF的写请求拒绝；合法客户端能完成登录后令牌轮换', async () => {
    expect(
      (await transport.fetcher('/api/v1/auth/login', { method: 'POST', body: '{}' })).status,
    ).toBe(403)
    await login()
    const data = await client.request('/me/profile', {
      method: 'PUT',
      body: { nickname: '新的名字', bio: null },
    })
    expect(data).toHaveProperty('user.nickname', '新的名字')
  })
})
describe('请求层失败处理', () => {
  const envelope = (code: string, data: unknown = null) => ({
    code,
    message: code,
    data,
    errors: [],
    request_id: 'test',
  })
  it('CSRF失败后只刷新令牌，不自动重放写操作', async () => {
    let writes = 0,
      refreshes = 0
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).endsWith('/auth/csrf')) {
        refreshes++
        return Response.json(envelope('OK', { csrf_token: String(refreshes) }))
      }
      writes++
      return Response.json(envelope('CSRF_FAILED'), { status: 403 })
    })
    const c = createClient(fetcher)
    await expect(c.request('/tracks', { method: 'POST', body: {} })).rejects.toMatchObject({
      code: 'CSRF_FAILED',
    })
    expect(writes).toBe(1)
    expect(refreshes).toBe(2)
  })
  it('网络与非JSON错误提供可读反馈', async () => {
    const c = createClient(
      async () => new Response('<html>upstream unavailable</html>', { status: 503 }),
    )
    await expect(c.request('/tracks')).rejects.toBeInstanceOf(HttpError)
    const broken = createClient(async () => {
      throw new TypeError('failed')
    })
    await expect(broken.request('/tracks')).rejects.toMatchObject({ code: 'NETWORK_ERROR' })
  })
  it('FormData不会手写Content-Type，写请求会携带Cookie与CSRF', async () => {
    const seen: RequestInit[] = []
    const c = createClient(async (input, init) => {
      if (String(input).endsWith('csrf'))
        return Response.json(envelope('OK', { csrf_token: 'abc' }))
      seen.push(init!)
      return Response.json(envelope('OK', { id: 1 }))
    })
    const form = new FormData()
    form.append('name', '音频')
    await c.request('/tracks', { method: 'POST', body: form })
    expect(seen[0]?.credentials).toBe('include')
    expect(new Headers(seen[0]?.headers).get('X-CSRFToken')).toBe('abc')
    expect(new Headers(seen[0]?.headers).has('Content-Type')).toBe(false)
  })
})
describe('模拟数据复原', () => {
  it('重置会清理新建内容和模拟会话', async () => {
    const core = createMockApi(storage, 0)
    await core.login('linjian', 'demo1234')
    await core.createPlaylist('新建歌单', '')
    await core.resetDemo()
    expect(await core.getMe()).toBeNull()
    expect(JSON.parse(storage.getItem(DATA_KEY)!).playlists).toHaveLength(4)
  })
})

describe('管理、注销与统计闭环', () => {
  it('拒绝越权管理并验证审核状态转换、审核人和删除级联', async () => {
    await login()
    await expect(
      client.request('/admin/tracks/7/review', {
        method: 'POST',
        body: { status: 'approved', comment: null },
      }),
    ).rejects.toMatchObject({ status: 403 })
    await login('admin')
    const overview = await transport.core.getAdminOverview()
    const id = overview.tracks.find((t) => t.status === 'pending')!.id
    const result = await client.request<any>(`/admin/tracks/${id}/review`, {
      method: 'POST',
      body: { status: 'approved', comment: '审核通过' },
    })
    expect(result.track.status).toBe('approved')
    expect(result.track.review.reviewer.id).toBe(99)
    await expect(
      client.request(`/admin/tracks/${id}/review`, {
        method: 'POST',
        body: { status: 'rejected', comment: null },
      }),
    ).rejects.toMatchObject({ status: 409, code: 'INVALID_STATE' })
    await client.request(`/admin/tracks/${id}/offline`, { method: 'POST' })
    const off = await client.request<any>(`/admin/tracks/${id}`)
    expect(off.track.review.comment).toBe('审核通过')
    await expect(client.request(`/tracks/${id}`)).rejects.toMatchObject({ status: 404 })
    await client.request(`/admin/tracks/${id}`, { method: 'DELETE' })
    const db = JSON.parse(storage.getItem(DATA_KEY)!)
    expect(db.comments.some((c: any) => c.trackId === id)).toBe(false)
    expect(db.playlists.some((p: any) => p.entries.some((e: any) => e.trackId === id))).toBe(false)
  })
  it('资料维护、日期校验、关联幂等、引用限制和赋权', async () => {
    await login('admin')
    const a = await client.request<any>('/admin/artists', {
      method: 'POST',
      body: { name: '测试歌手', bio: '简介' },
    })
    const b = await client.request<any>('/admin/albums', {
      method: 'POST',
      body: { name: '测试专辑', release_date: '2024-02-29', bio: '专辑简介' },
    })
    await expect(
      client.request(`/admin/albums/${b.album.id}`, {
        method: 'PUT',
        body: { name: '坏日期', bio: null, release_date: '2025-02-29' },
      }),
    ).rejects.toMatchObject({ status: 400, errors: [{ field: 'release_date' }] })
    const path = `/admin/albums/${b.album.id}/artists/${a.artist.id}`
    await client.request(path, { method: 'PUT' })
    await client.request(path, { method: 'PUT' })
    await expect(
      client.request(`/admin/artists/${a.artist.id}`, { method: 'DELETE' }),
    ).rejects.toMatchObject({ code: 'RESOURCE_IN_USE' })
    await client.request(path, { method: 'DELETE' })
    await client.request(path, { method: 'DELETE' })
    await client.request(`/admin/artists/${a.artist.id}`, { method: 'DELETE' })
    await client.request(`/admin/albums/${b.album.id}`, { method: 'DELETE' })
    await client.request('/admin/users/2/role', { method: 'PUT', body: { role: 'admin' } })
    await login('radio')
    await expect(client.request('/admin/statistics/tags')).resolves.toHaveProperty('items')
  })
  it('注销验密失败保留会话，成功后保留作者内容、删除歌单收藏并统计', async () => {
    await login()
    await expect(
      client.request('/me', { method: 'DELETE', body: { current_password: 'wrongpass' } }),
    ).rejects.toMatchObject({ code: 'INVALID_CREDENTIALS' })
    await expect(client.request('/me')).resolves.toHaveProperty('user')
    await client.request('/me', { method: 'DELETE', body: { current_password: 'demo1234' } })
    await expect(client.request('/me')).rejects.toMatchObject({ code: 'AUTH_REQUIRED' })
    const db = JSON.parse(storage.getItem(DATA_KEY)!)
    expect(db.users.some((u: any) => u.id === 1)).toBe(false)
    expect(db.playlists.some((p: any) => p.creatorId === 1)).toBe(false)
    expect(db.favorites.some((f: any) => f.userId === 1)).toBe(false)
    expect(db.tracks.some((t: any) => t.uploaderId === null)).toBe(true)
    await login('admin')
    const stats = await client.request<any>('/admin/statistics/deleted-uploads')
    expect(stats.counts.total).toBe(db.tracks.filter((t: any) => t.uploaderId === null).length)
    const tags = await client.request<any>('/admin/statistics/tags')
    for (const row of tags.items)
      expect(row.counts.total).toBe(
        row.counts.pending + row.counts.approved + row.counts.rejected + row.counts.offline,
      )
  })
})
