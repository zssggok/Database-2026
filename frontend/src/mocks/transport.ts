import { handleAdmin, AdminError } from './admin'
import { ApiError, createMockApi, DATA_KEY, SESSION_KEY, type StorageLike } from './api'
import type {
  Album,
  Artist,
  CommentView,
  Database,
  PlaylistView,
  Tag,
  TrackView,
  User,
} from '../types'
import type { Fetcher } from '../api/client'

const STAMP = '2026-11-25T09:00:00+08:00'
const person = (u: { id: number | null; name: string }) => ({ id: u.id, display_name: u.name })
const userDto = (u: User) => ({
  id: u.id,
  username: u.username,
  email: u.email,
  nickname: u.nickname || null,
  bio: u.bio || null,
  role: u.role,
  created_at: STAMP,
  updated_at: STAMP,
})
const artistDto = (a: Artist) => ({ id: a.id, name: a.name, bio: a.bio || null, created_at: STAMP })
const tagDto = (t: Tag) => ({ id: t.id, name: t.name, description: t.description || null })
const albumDto = (a: Album, artists: Artist[]) => ({
  id: a.id,
  name: a.name,
  bio: a.bio || null,
  release_date: a.releaseDate || null,
  artists: artists
    .filter((x) => a.artistIds.includes(x.id))
    .map((x) => ({ id: x.id, name: x.name })),
  created_at: STAMP,
})
export function trackDto(t: TrackView, scope?: 'public' | 'owned' | 'admin') {
  return {
    id: t.id,
    name: t.title,
    duration_seconds: t.durationSeconds,
    artists: t.artists.map((a) => ({ id: a.id, name: a.name })),
    album: t.album ? { id: t.album.id, name: t.album.name } : null,
    tags: t.tags.map((g) => ({ id: g.id, name: g.name })),
    uploader: person(t.uploader),
    status: t.status,
    created_at: t.createdAt,
    ...(scope
      ? {
          updated_at: t.createdAt,
          ...(scope === 'public'
            ? { audio_url: `/api/v1/tracks/${t.id}/audio` }
            : {
                preview_url: `/api/v1/${scope === 'owned' ? 'me' : 'admin'}/tracks/${t.id}/audio`,
                review:
                  t.review !== undefined
                    ? t.review
                    : t.status === 'approved' || t.status === 'rejected'
                      ? {
                          reviewer: { id: 99, display_name: '拾音管理员' },
                          reviewed_at: t.createdAt,
                          comment: t.reviewComment,
                        }
                      : null,
              }),
        }
      : {}),
  }
}
const playlistDto = (p: PlaylistView, detail = false) => ({
  id: p.id,
  name: p.name,
  bio: p.description || null,
  is_public: p.isPublic,
  creator: person(p.creator),
  created_at: p.createdAt,
  updated_at: p.createdAt,
  favorite_count: p.isPublic ? p.favoriteCount : null,
  visible_track_count: p.visibleTrackCount,
  ...(detail ? { is_favorited: p.isFavorite, can_edit: p.canEdit, can_delete: p.canDelete } : {}),
})
const commentDto = (c: CommentView) => ({
  id: c.id,
  content: c.content,
  author: person(c.author),
  created_at: c.createdAt,
  can_delete: c.canDelete,
})

class WireError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public field = 'non_field_errors',
  ) {
    super(message)
  }
}
function invalid(message: string, field?: string): never {
  throw new WireError(400, 'VALIDATION_ERROR', message, field)
}
const positive = (value: unknown, field = 'id') => {
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 1 || value > 2147483647)
    invalid('请提供有效的正整数编号', field)
  return value as number
}
function paginate<T>(items: T[], url: URL) {
  const page = Number(url.searchParams.get('page') ?? 1),
    size = Number(url.searchParams.get('page_size') ?? 20)
  if (!Number.isInteger(page) || page < 1 || !Number.isInteger(size) || size < 1 || size > 100)
    invalid('分页参数不合法', 'page')
  return {
    items: items.slice((page - 1) * size, page * size),
    pagination: {
      page,
      page_size: size,
      total: items.length,
      total_pages: Math.ceil(items.length / size),
    },
  }
}
function ids(value: unknown, field: string) {
  if (!Array.isArray(value)) invalid('请提供编号数组', field)
  const result = (value as unknown[]).map((v) => positive(v, field))
  if (new Set(result).size !== result.length) invalid('编号不能重复', field)
  return result
}
function text(value: unknown, field: string, nullable = false): string {
  if (value === null && nullable) return ''
  if (typeof value !== 'string') invalid('请提供文字', field)
  return value as string
}

async function readAudio(file: File) {
  const bytes = await file.arrayBuffer()
  const view = new DataView(bytes)
  const ascii = (offset: number, size: number) =>
    new TextDecoder().decode(bytes.slice(offset, offset + size))
  let seconds = 0
  if (bytes.byteLength >= 44 && ascii(0, 4) === 'RIFF' && ascii(8, 4) === 'WAVE') {
    let byteRate = 0,
      dataSize = 0
    for (let offset = 12; offset + 8 <= bytes.byteLength;) {
      const size = view.getUint32(offset + 4, true)
      if (offset + 8 + size > bytes.byteLength) invalid('音频数据不完整', 'audio')
      const kind = ascii(offset, 4)
      if (kind === 'fmt ' && size >= 16) byteRate = view.getUint32(offset + 16, true)
      if (kind === 'data') dataSize += size
      offset += 8 + size + (size % 2)
    }
    seconds = byteRate > 0 ? dataSize / byteRate : 0
  } else if (typeof Audio !== 'undefined') {
    seconds = await new Promise<number>((resolve, reject) => {
      const url = URL.createObjectURL(file),
        audio = new Audio()
      const timer = setTimeout(() => finish(0), 10000)
      function finish(value: number) {
        clearTimeout(timer)
        audio.removeAttribute('src')
        audio.load()
        URL.revokeObjectURL(url)
        value > 0 && Number.isFinite(value)
          ? resolve(value)
          : reject(new WireError(400, 'VALIDATION_ERROR', '无法读取音频时长，请检查文件', 'audio'))
      }
      audio.onloadedmetadata = () => finish(audio.duration)
      audio.onerror = () => finish(0)
      audio.preload = 'metadata'
      audio.src = url
    })
  }
  if (!Number.isFinite(seconds) || seconds <= 0) invalid('无法读取音频时长，请检查文件', 'audio')
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
    .map((v) => v.toString(16).padStart(2, '0'))
    .join('')
  return { seconds: Math.ceil(seconds), hash }
}

export function createMockTransport(storage: StorageLike, latency = 140) {
  const core = createMockApi(storage, 0)
  const uploads = new Map<number, string>()
  let token = crypto.randomUUID()
  const db = () => JSON.parse(storage.getItem(DATA_KEY)!) as Database
  const fetcher: Fetcher = async (input, init = {}) => {
    if (latency) await new Promise((r) => setTimeout(r, latency))
    const url = new URL(String(input), 'http://shiyin.test')
    const path = url.pathname.replace(/^\/api\/v1/, '')
    const method = init.method || 'GET'
    const requestId = crypto.randomUUID()
    const response = (data: unknown, status = 200, code = 'OK', message = '成功', field?: string) =>
      new Response(
        JSON.stringify({
          code,
          message,
          data,
          errors: field ? [{ field, code: 'INVALID', message }] : [],
          request_id: requestId,
        }),
        {
          status,
          headers: {
            'Content-Type': 'application/json',
            'X-Request-ID': requestId,
            'Cache-Control': 'no-store',
          },
        },
      )
    const body = (keys: string[], required = keys): Record<string, unknown> => {
      let value: unknown
      try {
        value = init.body === undefined ? {} : JSON.parse(String(init.body))
      } catch {
        throw new WireError(400, 'INVALID_JSON', 'JSON 格式不正确')
      }
      if (!value || typeof value !== 'object' || Array.isArray(value)) invalid('请提供 JSON 对象')
      const b = value as Record<string, unknown>
      for (const key of Object.keys(b)) if (!keys.includes(key)) invalid('未知字段', key)
      for (const key of required) if (!(key in b)) invalid('缺少必填字段', key)
      return b
    }
    try {
      await core.getMe() // initialize demo database, but does not authenticate guests
      if (!url.pathname.startsWith('/api/v1/')) throw new WireError(404, 'NOT_FOUND', '接口不存在')
      for (const key of url.searchParams.keys()) {
        const allowed =
          path === '/tracks'
            ? ['name', 'artist', 'artist_id', 'album_id', 'tag_id', 'tag_ids', 'sort', 'page', 'page_size']
            : /^\/(artists|albums|tags)$/.test(path)
              ? ['q', 'artist_id', 'page', 'page_size']
              : ['page', 'page_size', 'status']
        if (!allowed.includes(key)) invalid('未知查询参数', key)
      }
      if (
        ['POST', 'PUT', 'DELETE'].includes(method) &&
        new Headers(init.headers).get('X-CSRFToken') !== token
      )
        throw new WireError(403, 'CSRF_FAILED', '安全令牌已失效')
      if (path === '/auth/csrf' && method === 'GET') return response({ csrf_token: token })
      if (path === '/auth/login' && method === 'POST') {
        const b = body(['username', 'password'])
        const user = await core.login(text(b.username, 'username'), text(b.password, 'password'))
        token = crypto.randomUUID()
        return response({ user: userDto(user), csrf_token: token })
      }
      if (path === '/auth/register' && method === 'POST') {
        const b = body(
          ['username', 'email', 'password', 'nickname'],
          ['username', 'email', 'password'],
        )
        const user = await core.register({
          username: text(b.username, 'username'),
          email: text(b.email, 'email'),
          password: text(b.password, 'password'),
          nickname: b.nickname == null ? '' : text(b.nickname, 'nickname'),
        })
        return response({ user: userDto(user) }, 201)
      }
      if (path === '/auth/logout' && method === 'POST') {
        body([])
        await core.logout()
        token = crypto.randomUUID()
        return response({ csrf_token: token })
      }
      if (path === '/me' && method === 'GET') {
        const user = await core.getMe()
        if (!user) throw new WireError(401, 'AUTH_REQUIRED', '请先登录')
        return response({ user: userDto(user) })
      }
      if (path === '/me' && method === 'DELETE') {
        const u = await core.getMe()
        if (!u) throw new WireError(401, 'AUTH_REQUIRED', '请先登录')
        const b = body(['current_password'])
        const password = text(b.current_password, 'current_password')
        if (!password || password.length > 128)
          invalid('请输入当前密码，最多128字符', 'current_password')
        try {
          await core.login(u.username, password)
        } catch {
          throw new WireError(401, 'INVALID_CREDENTIALS', '当前密码不正确', 'current_password')
        }
        const latest = db(),
          owned = new Set(latest.playlists.filter((p) => p.creatorId === u.id).map((p) => p.id))
        latest.users = latest.users.filter((x) => x.id !== u.id)
        latest.tracks.forEach((t) => {
          if (t.uploaderId === u.id) t.uploaderId = null
          if (t.review?.reviewer.id === u.id)
            t.review.reviewer = { id: null, display_name: '该用户已注销' }
        })
        latest.comments.forEach((c) => {
          if (c.userId === u.id) c.userId = null
        })
        latest.playlists = latest.playlists.filter((p) => !owned.has(p.id))
        latest.favorites = latest.favorites.filter(
          (f) => f.userId !== u.id && !owned.has(f.playlistId),
        )
        delete latest.demoCredentials[String(u.id)]
        storage.setItem(DATA_KEY, JSON.stringify(latest))
        storage.removeItem(SESSION_KEY)
        token = crypto.randomUUID()
        return response(null)
      }
      if (
        path.startsWith('/admin/') &&
        (['POST', 'PUT', 'DELETE'].includes(method) ||
          ['/admin/statistics/tags', '/admin/statistics/deleted-uploads'].includes(path))
      ) {
        const actor = await core.getMe()
        if (!actor) throw new WireError(401, 'AUTH_REQUIRED', '请先登录')
        const latest = db()
        const result = handleAdmin(path, method, body, latest, actor)
        storage.setItem(DATA_KEY, JSON.stringify(latest))
        if (result && 'trackId' in result)
          return response({
            track: trackDto(await core.getTrack(result.trackId as number, 'admin'), 'admin'),
          })
        if (result && 'catalogId' in result) {
          const id = result.catalogId,
            kind = result.kind
          return response(
            kind === 'artists'
              ? { artist: artistDto(latest.artists.find((x) => x.id === id)!) }
              : kind === 'albums'
                ? {
                    album: albumDto(
                      latest.albums.find((x) => x.id === id)!,
                      latest.artists,
                    ),
                  }
                : { tag: tagDto(latest.tags.find((x) => x.id === id)!) },
            method === 'POST' ? 201 : 200,
          )
        }
        return response(result)
      }
      if (path === '/me/profile' && method === 'PUT') {
        const b = body(['nickname', 'bio'])
        return response({
          user: userDto(
            await core.updateProfile(text(b.nickname, 'nickname', true), text(b.bio, 'bio', true)),
          ),
        })
      }
      if (path === '/tracks' && method === 'GET') {
        const q = url.searchParams
        const page = Number(q.get('page') ?? 1),
          pageSize = Number(q.get('page_size') ?? 20)
        const sort = q.get('sort')
        if (sort !== null && sort !== 'newest' && sort !== 'oldest' && sort !== 'title' && sort !== 'duration') {
          invalid('不支持的排序方式', 'sort')
        }
        const tags = q.get('tag_ids')?.split(',')
        if (tags && (tags.length > 50 || tags.some((tag) => !/^\d{1,10}$/.test(tag)))) invalid('标签编号无效', 'tag_ids')
        const result = await core.getTracks({
          title: q.get('name') || undefined,
          artist: q.get('artist') || undefined,
          tagId: q.has('tag_id') ? positive(Number(q.get('tag_id')), 'tag_id') : undefined,
          tagIds: tags?.map((tag) => positive(Number(tag), 'tag_ids')),
          artistId: q.has('artist_id') ? positive(Number(q.get('artist_id')), 'artist_id') : undefined,
          albumId: q.has('album_id') ? positive(Number(q.get('album_id')), 'album_id') : undefined,
          sort: sort || undefined,
          page,
          pageSize,
        })
        return response({
          items: result.items.map((t) => trackDto(t)),
          pagination: {
            page,
            page_size: pageSize,
            total: result.total,
            total_pages: Math.ceil(result.total / pageSize),
          },
        })
      }
      const trackMatch = path.match(/^\/(me\/|admin\/)?tracks\/(\d+)$/)
      if (trackMatch && method === 'GET') {
        const scope =
          trackMatch[1] === 'me/' ? 'owned' : trackMatch[1] === 'admin/' ? 'admin' : 'public'
        return response({
          track: trackDto(await core.getTrack(positive(Number(trackMatch[2])), scope), scope),
        })
      }
      if (path === '/me/tracks' || path === '/admin/tracks') {
        if (method === 'GET') {
          const items =
            path === '/me/tracks'
              ? await core.getMyTracks()
              : (await core.getAdminOverview()).tracks
          const status = url.searchParams.get('status')
          if (status && !['pending', 'approved', 'rejected', 'offline'].includes(status))
            invalid('音乐状态不合法', 'status')
          const filtered = items
            .filter((t) => !status || t.status === status)
            .sort((a, b) => b.createdAt.localeCompare(a.createdAt) || b.id - a.id)
          if (path === '/admin/tracks' && status === 'pending') filtered.reverse()
          return response(
            paginate(
              filtered.map((t) => trackDto(t)),
              url,
            ),
          )
        }
      }
      if (path === '/tracks' && method === 'POST') {
        const form = init.body
        if (!(form instanceof FormData))
          throw new WireError(415, 'UNSUPPORTED_MEDIA_TYPE', '上传需要 multipart/form-data')
        for (const key of form.keys())
          if (
            !['audio', 'name', 'album_id', 'artist_ids', 'tag_ids'].includes(key) ||
            form.getAll(key).length !== 1
          )
            invalid('未知或重复字段', key)
        const audio = form.get('audio')
        if (!(audio instanceof File) || !audio.size) invalid('请选择有效音频', 'audio')
        if (audio.size > 52428800)
          throw new WireError(413, 'PAYLOAD_TOO_LARGE', '音频不能超过 50 MiB', 'audio')
        if (!/\.(mp3|wav|flac)$/i.test(audio.name))
          throw new WireError(415, 'UNSUPPORTED_MEDIA_TYPE', '只支持 MP3、FLAC、WAV', 'audio')
        let artistIds: unknown, tagIds: unknown
        try {
          artistIds = JSON.parse(String(form.get('artist_ids')))
          tagIds = JSON.parse(String(form.get('tag_ids')))
        } catch {
          invalid('歌手和标签需要 JSON 数组')
        }
        const parsed = await readAudio(audio)
        if (
          db().tracks.some(
            (t) => (t as typeof t & { audioHash?: string }).audioHash === parsed.hash,
          )
        )
          throw new WireError(409, 'AUDIO_EXISTS', '相同音频已存在')
        const t = await core.saveTrack({
          title: text(form.get('name'), 'name'),
          artistIds: ids(artistIds, 'artist_ids'),
          tagIds: ids(tagIds, 'tag_ids'),
          albumId: form.has('album_id') ? positive(Number(form.get('album_id')), 'album_id') : null,
          file: audio,
          durationSeconds: parsed.seconds,
        })
        const latest = db()
        Object.assign(
          latest.tracks.find((x) => x.id === t.id)!,
          { audioHash: parsed.hash },
        )
        storage.setItem(DATA_KEY, JSON.stringify(latest))
        uploads.set(t.id, URL.createObjectURL(audio))
        return response({ track: trackDto(t, 'owned') }, 201)
      }
      const editTrack = path.match(/^\/tracks\/(\d+)$/)
      if (editTrack && method === 'PUT') {
        const b = body(['name', 'album_id', 'artist_ids', 'tag_ids'])
        return response({
          track: trackDto(
            await core.saveTrack(
              {
                title: text(b.name, 'name'),
                artistIds: ids(b.artist_ids, 'artist_ids'),
                tagIds: ids(b.tag_ids, 'tag_ids'),
                albumId: b.album_id === null ? null : positive(b.album_id, 'album_id'),
              },
              Number(editTrack[1]),
            ),
            'owned',
          ),
        })
      }
      if (/^\/(artists|albums|tags)$/.test(path) && method === 'GET') {
        const catalog = await core.getCatalog()
        const key = path.slice(1) as 'artists' | 'albums' | 'tags'
        const items =
          key === 'artists'
            ? catalog.artists.map(artistDto)
            : key === 'albums'
              ? catalog.albums.map((a) => albumDto(a, catalog.artists))
              : catalog.tags.map(tagDto)
        return response(
          paginate(
            items.filter((x) =>
              x.name.toLowerCase().includes((url.searchParams.get('q') || '').toLowerCase()),
            ),
            url,
          ),
        )
      }
      const catalogDetail = path.match(/^\/(artists|albums|tags)\/(\d+)$/)
      if (catalogDetail && method === 'GET') {
        const id = positive(Number(catalogDetail[2]))
        const catalog = await core.getCatalog()
        const kind = catalogDetail[1] as 'artists' | 'albums' | 'tags'
        const item = kind === 'artists'
          ? catalog.artists.filter((artist) => artist.id === id).map(artistDto)[0]
          : kind === 'albums'
            ? catalog.albums.filter((album) => album.id === id).map((album) => albumDto(album, catalog.artists))[0]
            : catalog.tags.filter((tag) => tag.id === id).map(tagDto)[0]
        if (!item) throw new WireError(404, 'NOT_FOUND', '资料不存在')
        return response({ [kind.slice(0, -1)]: item })
      }
      if (path === '/playlists/hot' && method === 'GET')
        return response({
          items: (await core.getPlaylists())
            .slice(0, 10)
            .map((p) => ({ id: p.id, name: p.name, favorite_count: p.favoriteCount })),
        })
      if (path === '/playlists' && method === 'POST') {
        const b = body(['name', 'bio'], ['name'])
        return response(
          {
            playlist: playlistDto(
              await core.createPlaylist(
                text(b.name, 'name'),
                b.bio == null ? '' : text(b.bio, 'bio'),
              ),
              true,
            ),
          },
          201,
        )
      }
      if (path === '/me/playlists' && method === 'GET')
        return response(
          paginate(
            (await core.getMyPlaylists())
              .sort((a, b) => b.createdAt.localeCompare(a.createdAt) || b.id - a.id)
              .map((p) => playlistDto(p)),
            url,
          ),
        )
      if (path === '/me/favorites' && method === 'GET')
        return response(
          paginate(
            (await core.getFavorites()).map((p) => ({
              playlist: playlistDto(p),
              favorited_at:
                db().favorites.find(
                  (f) => f.playlistId === p.id && f.userId === Number(storage.getItem(SESSION_KEY)),
                )?.createdAt || STAMP,
            })),
            url,
          ),
        )
      const pMatch = path.match(/^\/playlists\/(\d+)(?:\/(tracks|favorite)(?:\/(\d+|swap|batch))?)?$/)
      if (pMatch) {
        const id = positive(Number(pMatch[1]))
        const part = pMatch[2],
          entry = pMatch[3]
        if (!part && method === 'GET')
          return response({ playlist: playlistDto((await core.getPlaylist(id)).playlist, true) })
        if (!part && method === 'PUT') {
          const b = body(['name', 'bio', 'is_public'])
          if (typeof b.is_public !== 'boolean') invalid('公开状态必须为布尔值', 'is_public')
          return response({
            playlist: playlistDto(
              await core.updatePlaylist(id, {
                name: text(b.name, 'name'),
                description: text(b.bio, 'bio', true),
                isPublic: b.is_public as boolean,
              }),
              true,
            ),
          })
        }
        if (!part && method === 'DELETE') {
          await core.deletePlaylist(id)
          return response(null)
        }
        if (part === 'favorite' && method === 'PUT') {
          await core.favoritePlaylist(id)
          return response({ is_favorited: true })
        }
        if (part === 'favorite' && method === 'DELETE') {
          await core.cancelFavorite(id)
          return response({ is_favorited: false })
        }
        if (part === 'tracks' && !entry && method === 'GET')
          return response(
            paginate(
              (await core.getPlaylist(id)).tracks.map((t) => ({
                position: t.position,
                track: trackDto(t),
              })),
              url,
            ),
          )
        if (part === 'tracks' && !entry && method === 'POST') {
          const b = body(['track_id'])
          const tid = positive(b.track_id, 'track_id')
          await core.addPlaylistTrack(id, tid)
          const p = await core.getPlaylist(id)
          return response(
            { track_id: tid, position: p.tracks.find((t) => t.id === tid)!.position },
            201,
          )
        }
        if (part === 'tracks' && entry === 'batch' && method === 'POST') {
          const b = body(['action', 'track_ids', 'previous'], ['action', 'track_ids'])
          const selected = ids(b.track_ids, 'track_ids')
          if (!selected.length || !['add', 'remove', 'reorder'].includes(String(b.action))) invalid('请选择有效的歌单操作和曲目')
          const user = await core.getMe()
          if (!user) throw new WireError(401, 'AUTH_REQUIRED', '请先登录')
          await core.getPlaylist(id)
          const latest = db()
          const playlist = latest.playlists.find((p) => p.id === id)
          if (!playlist) throw new WireError(404, 'NOT_FOUND', '歌单不存在')
          if (playlist.creatorId !== user.id) throw new WireError(403, 'PERMISSION_DENIED', '没有操作权限')
          const approved = new Set(latest.tracks.filter((t) => t.status === 'approved').map((t) => t.id))
          if (b.action === 'add') {
            const existing = new Set(playlist.entries.map((entry) => entry.trackId))
            if (selected.some((id) => existing.has(id))) throw new WireError(409, 'TRACK_ALREADY_IN_PLAYLIST', '所选音乐已有曲目在歌单中')
            if (selected.some((id) => !approved.has(id))) throw new WireError(404, 'NOT_FOUND', '音乐不存在')
            const highest = playlist.entries.reduce((position, entry) => Math.max(position, entry.position), 0)
            selected.forEach((trackId, index) => playlist.entries.push({ trackId, position: highest + index + 1 }))
          } else if (b.action === 'remove') {
            playlist.entries = playlist.entries.filter((entry) => !selected.includes(entry.trackId))
          } else {
            const previous = ids(b.previous, 'previous')
            const visible = playlist.entries.filter((entry) => approved.has(entry.trackId)).sort((a, b) => a.position - b.position)
            const from = visible.findIndex((entry) => entry.trackId === selected[0])
            const to = visible.findIndex((entry) => entry.trackId === selected[1])
            if (selected.length !== 2 || previous.length !== 2 || visible[from]?.position !== previous[0] || visible[to]?.position !== previous[1]) {
              throw new WireError(409, 'CONFLICT', '可播放曲目已变化，请刷新歌单后重试')
            }
            const ordered = visible.map((entry) => entry.trackId)
            ordered.splice(from, 1)
            ordered.splice(to, 0, selected[0]!)
            visible.forEach((entry, index) => { entry.trackId = ordered[index]! })
          }
          storage.setItem(DATA_KEY, JSON.stringify(latest))
          return response(null)
        }
        if (part === 'tracks' && entry === 'swap' && method === 'POST') {
          const b = body(['track_a_id', 'track_b_id'])
          const a = positive(b.track_a_id, 'track_a_id'),
            c = positive(b.track_b_id, 'track_b_id')
          if (a === c) invalid('请选择两首不同的音乐')
          const p = db().playlists.find((p) => p.id === id)
          if (!p) throw new WireError(404, 'NOT_FOUND', '歌单不存在')
          const entries = [...p.entries].sort((x, y) => x.position - y.position)
          const ai = entries.findIndex((x) => x.trackId === a),
            bi = entries.findIndex((x) => x.trackId === c)
          if (ai < 0 || bi < 0) throw new WireError(404, 'NOT_FOUND', '需要交换的音乐不在歌单内')
          if (Math.abs(ai - bi) === 1) await core.movePlaylistTrack(id, a, bi > ai ? 1 : -1)
          else {
            await core.updatePlaylist(id, {
              name: p.name,
              description: p.description,
              isPublic: p.isPublic,
            })
            const latest = db()
            const target = latest.playlists.find((x) => x.id === id)!
            const x = target.entries.find((e) => e.trackId === a)!,
              y = target.entries.find((e) => e.trackId === c)!
            ;[x.position, y.position] = [y.position, x.position]
            storage.setItem(DATA_KEY, JSON.stringify(latest))
          }
          return response(null)
        }
        if (part === 'tracks' && entry && /^\d+$/.test(entry) && method === 'DELETE') {
          await core.removePlaylistTrack(id, positive(Number(entry)))
          return response(null)
        }
      }
      const comments = path.match(/^\/tracks\/(\d+)\/comments$/)
      if (comments && method === 'GET')
        return response(
          paginate((await core.getComments(Number(comments[1]))).map(commentDto), url),
        )
      if (comments && method === 'POST') {
        const b = body(['content'])
        return response(
          {
            comment: commentDto(
              await core.addComment(Number(comments[1]), text(b.content, 'content')),
            ),
          },
          201,
        )
      }
      const deleteComment = path.match(/^\/comments\/(\d+)$/)
      if (deleteComment && method === 'DELETE') {
        await core.deleteComment(Number(deleteComment[1]))
        return response(null)
      }
      if (path === '/admin/statistics/library' && method === 'GET') {
        const { tracks } = await core.getAdminOverview()
        const counts = { pending: 0, approved: 0, rejected: 0, offline: 0, total: tracks.length }
        const pending = { under_day: 0, under_week: 0, older: 0 }
        const monthly = new Map<string, number>()
        for (const track of tracks) {
          counts[track.status]++
          const month = track.createdAt.slice(0, 7)
          monthly.set(month, (monthly.get(month) || 0) + 1)
          if (track.status === 'pending') {
            const days = (Date.now() - Date.parse(track.createdAt)) / 86_400_000
            pending[days < 1 ? 'under_day' : days < 7 ? 'under_week' : 'older']++
          }
        }
        return response({ counts, pending, monthly: [...monthly].sort(([a], [b]) => b.localeCompare(a))
          .slice(0, 12).map(([month, count]) => ({ month, count })) })
      }
      if (path === '/admin/statistics/uploads' && method === 'GET') {
        const overview = await core.getAdminOverview()
        return response(
          paginate(
            overview.users.map((u) => {
              const counts = { pending: 0, approved: 0, rejected: 0, offline: 0, total: 0 }
              overview.tracks
                .filter((t) => t.uploaderId === u.id)
                .forEach((t) => {
                  counts[t.status]++
                  counts.total++
                })
              return { user: person(u), counts }
            }),
            url,
          ),
        )
      }
      throw new WireError(404, 'NOT_FOUND', '该接口未纳入本轮演示范围')
    } catch (error) {
      if (error instanceof WireError || error instanceof AdminError)
        return response(null, error.status, error.code, error.message, error.field)
      if (error instanceof ApiError) {
        const code =
          error.code === 'UNAUTHENTICATED'
            ? path === '/auth/login'
              ? 'INVALID_CREDENTIALS'
              : 'AUTH_REQUIRED'
            : error.code === 'FORBIDDEN'
              ? 'PERMISSION_DENIED'
              : error.code === 'CONFLICT'
                ? path === '/auth/register'
                  ? error.message.includes('邮箱')
                    ? 'EMAIL_EXISTS'
                    : 'USERNAME_EXISTS'
                  : 'TRACK_ALREADY_IN_PLAYLIST'
                : error.code === 'VALIDATION'
                  ? 'VALIDATION_ERROR'
                  : error.code === 'NOT_FOUND'
                    ? 'NOT_FOUND'
                    : 'INTERNAL_ERROR'
        const status =
          error.code === 'UNAUTHENTICATED'
            ? 401
            : error.code === 'FORBIDDEN'
              ? 403
              : error.code === 'NOT_FOUND'
                ? 404
                : error.code === 'CONFLICT'
                  ? 409
                  : error.code === 'VALIDATION'
                    ? 400
                    : 500
        return response(
          null,
          status,
          code,
          error.message,
          error.code === 'VALIDATION' ? error.field : undefined,
        )
      }
      return response(null, 500, 'INTERNAL_ERROR', '演示请求未完成，请重置演示数据或稍后重试')
    }
  }
  return {
    fetcher,
    core,
    resolveAudio(url: string) {
      const m = url.match(/^\/api\/v1\/(?:me\/|admin\/)?tracks\/(\d+)\/audio$/)
      if (!m) return ''
      return (
        uploads.get(Number(m[1])) || db().tracks.find((t) => t.id === Number(m[1]))?.audioUrl || ''
      )
    },
    async reset() {
      for (const url of uploads.values()) URL.revokeObjectURL(url)
      uploads.clear()
      await core.resetDemo()
      token = crypto.randomUUID()
    },
  }
}
