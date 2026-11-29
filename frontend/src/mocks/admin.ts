import type { Database, Track, User } from '../types'
export class AdminError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public field = 'non_field_errors',
  ) {
    super(message)
  }
}
const fail = (status: number, code: string, message: string, field?: string): never => {
  throw new AdminError(status, code, message, field)
}
export function handleAdmin(
  path: string,
  method: string,
  body: (keys: string[], required?: string[]) => Record<string, unknown>,
  db: Database,
  actor: User,
) {
  if (actor.role !== 'admin') fail(403, 'PERMISSION_DENIED', '需要管理员身份')
  const name = (v: unknown, field: string, max: number, nullable = false): string | null => {
    if (v === null && nullable) return null
    if (typeof v !== 'string' || (!nullable && !v.trim()) || [...v].length > max)
      fail(400, 'VALIDATION_ERROR', `请输入有效内容，最多 ${max} 字符`, field)
    return (v as string).trim() || null
  }
  const counts = (tracks: Track[]) => {
    const c = { pending: 0, approved: 0, rejected: 0, offline: 0, total: tracks.length }
    tracks.forEach((t) => c[t.status]++)
    return c
  }
  if (path === '/admin/statistics/tags' && method === 'GET')
    return {
      items: [...db.tags]
        .sort((a, b) => a.id - b.id)
        .map((t) => ({
          tag: { id: t.id, name: t.name },
          counts: counts(db.tracks.filter((x) => x.tagIds.includes(t.id))),
        })),
    }
  if (path === '/admin/statistics/deleted-uploads' && method === 'GET')
    return {
      uploader: { id: null, display_name: '该用户已注销' },
      counts: counts(db.tracks.filter((t) => t.uploaderId === null)),
    }
  const role = path.match(/^\/admin\/users\/(\d+)\/role$/)
  if (role && method === 'PUT') {
    const b = body(['role'])
    if (b.role !== 'admin') fail(400, 'VALIDATION_ERROR', '只支持授予管理员', 'role')
    const u = db.users.find((u) => u.id === Number(role[1]))
    if (!u) return fail(404, 'NOT_FOUND', '用户不存在')
    u.role = 'admin'
    return { id: u.id, role: u.role }
  }
  const tm = path.match(/^\/admin\/tracks\/(\d+)(?:\/(review|offline))?$/)
  if (tm) {
    const t = db.tracks.find((t) => t.id === Number(tm[1]))
    if (!t) return fail(404, 'NOT_FOUND', '音乐不存在')
    if (method === 'DELETE' && !tm[2]) {
      db.tracks = db.tracks.filter((x) => x.id !== t.id)
      db.comments = db.comments.filter((c) => c.trackId !== t.id)
      db.playlists.forEach((p) => (p.entries = p.entries.filter((e) => e.trackId !== t.id)))
      return null
    }
    if (method === 'POST' && tm[2] === 'review') {
      const b = body(['status', 'comment'])
      if (!['approved', 'rejected'].includes(String(b.status)))
        fail(400, 'VALIDATION_ERROR', '请选择通过或拒绝', 'status')
      const comment = name(b.comment, 'comment', 2000, true)
      if (t.status !== 'pending') fail(409, 'INVALID_STATE', '只能审核待审核音乐')
      t.status = b.status as 'approved' | 'rejected'
      t.reviewComment = comment
      t.review = {
        reviewer: { id: actor.id, display_name: actor.nickname || actor.username },
        reviewed_at: new Date().toISOString(),
        comment,
      }
      return { trackId: t.id }
    }
    if (method === 'POST' && tm[2] === 'offline') {
      body([])
      if (t.status !== 'approved') fail(409, 'INVALID_STATE', '只能下架已通过音乐')
      t.status = 'offline'
      return { trackId: t.id }
    }
  }
  const relation = path.match(/^\/admin\/albums\/(\d+)\/artists\/(\d+)$/)
  if (relation && ['PUT', 'DELETE'].includes(method)) {
    body([])
    const a = db.albums.find((a) => a.id === Number(relation[1])),
      id = Number(relation[2])
    if (!a || !db.artists.some((a) => a.id === id))
      return fail(404, 'NOT_FOUND', '专辑或歌手不存在')
    a.artistIds = a.artistIds.filter((x) => x !== id)
    if (method === 'PUT') a.artistIds.push(id)
    a.artistIds.sort((a, b) => a - b)
    return null
  }
  const cm = path.match(/^\/admin\/(artists|albums|tags)(?:\/(\d+))?$/)
  if (cm && ['POST', 'PUT', 'DELETE'].includes(method)) {
    const kind = cm[1] as 'artists' | 'albums' | 'tags',
      id = Number(cm[2]),
      list = db[kind]
    const item = list.find((x) => x.id === id)
    if (method !== 'POST' && !item) return fail(404, 'NOT_FOUND', '资料不存在')
    if (method === 'DELETE') {
      const used =
        kind === 'artists'
          ? db.tracks.some((t) => t.artistIds.includes(id)) ||
            db.albums.some((a) => a.artistIds.includes(id))
          : kind === 'albums'
            ? db.tracks.some((t) => t.albumId === id) ||
              db.albums.some((a) => a.id === id && a.artistIds.length > 0)
            : db.tracks.some((t) => t.tagIds.includes(id))
      if (used) fail(409, 'RESOURCE_IN_USE', '资料仍被引用，请先解除关联')
      list.splice(
        list.findIndex((x) => x.id === id),
        1,
      )
      return null
    }
    const keys =
      kind === 'albums'
        ? ['name', 'bio', 'release_date']
        : kind === 'artists'
          ? ['name', 'bio']
          : ['name', 'description']
    const b = body(keys, method === 'POST' ? ['name'] : keys)
    const n = name(b.name, 'name', kind === 'tags' ? 50 : 100)!
    if (kind === 'tags' && db.tags.some((t) => t.id !== id && t.name === n))
      fail(409, 'TAG_EXISTS', '标签名称已存在', 'name')
    const info = name(
      b[kind === 'tags' ? 'description' : 'bio'] ?? null,
      kind === 'tags' ? 'description' : 'bio',
      kind === 'tags' ? 255 : 2000,
      true,
    )
    const date = b.release_date ?? null
    if (
      kind === 'albums' &&
      date !== null &&
      (typeof date !== 'string' ||
        !/^\d{4}-\d{2}-\d{2}$/.test(date) ||
        !Number.isFinite(Date.parse(date)) ||
        new Date(date).toISOString().slice(0, 10) !== date)
    )
      fail(400, 'VALIDATION_ERROR', '请输入真实日期', 'release_date')
    const value =
      kind === 'albums'
        ? {
            name: n,
            bio: info,
            releaseDate: date as string | null,
            artistIds: item && 'artistIds' in item ? item.artistIds : [],
          }
        : kind === 'artists'
          ? { name: n, bio: info || '' }
          : { name: n, description: info }
    if (item) Object.assign(item, value)
    else list.push({ id: Math.max(0, ...list.map((x) => x.id)) + 1, ...value } as never)
    return { catalogId: item?.id ?? list[list.length - 1]!.id, kind }
  }
  return fail(404, 'NOT_FOUND', '接口不存在')
}
