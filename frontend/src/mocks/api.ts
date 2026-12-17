import { createSeed } from './seed'
import type { Database, MusicApi, Playlist, Track, TrackDraft, User } from '../types'

export class ApiError extends Error {
  constructor(
    public code:
      'UNAUTHENTICATED' | 'FORBIDDEN' | 'NOT_FOUND' | 'VALIDATION' | 'CONFLICT' | 'STORAGE',
    message: string,
    public field = 'non_field_errors',
  ) {
    super(message)
    this.name = 'ApiError'
  }
}
export interface StorageLike {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
  removeItem(key: string): void
}
export const DATA_KEY = 'shiyin.demo.data.v1'
export const SESSION_KEY = 'shiyin.demo.session.v1'

// These are frontend contracts, not frozen HTTP routes. The future backend adapter implements MusicApi.
export function createMockApi(
  storage: StorageLike,
  latency = 160,
): Omit<MusicApi, 'adminRequest' | 'deleteAccount' | 'getArtist' | 'getAlbum' | 'changePlaylistTracks'> {
  const fail = (message: string, field = 'non_field_errors'): never => {
    throw new ApiError('VALIDATION', message, field)
  }
  const save = (db: Database) => {
    try {
      storage.setItem(DATA_KEY, JSON.stringify(db))
    } catch {
      throw new ApiError('STORAGE', '浏览器存储空间不足，请清理演示数据后重试')
    }
  }
  const read = (): Database => {
    try {
      const raw = storage.getItem(DATA_KEY)
      if (raw) {
        const db = JSON.parse(raw)
        if (
          db.version === 1 &&
          Array.isArray(db.tracks) &&
          Array.isArray(db.users) &&
          Array.isArray(db.playlists)
        )
          return db
      }
    } catch {
      /* recover only corrupt demo data */
    }
    const db = createSeed()
    save(db)
    return db
  }
  const current = (db: Database) =>
    db.users.find((u) => u.id === Number(storage.getItem(SESSION_KEY))) ?? null
  const auth = (db: Database): User => {
    const user = current(db)
    if (!user) throw new ApiError('UNAUTHENTICATED', '请先登录，再进行这个操作')
    return user
  }
  const track = (db: Database, id: number) => {
    const item = db.tracks.find((t) => t.id === id)
    if (!item) throw new ApiError('NOT_FOUND', '这首音乐不存在')
    return item
  }
  const list = (db: Database, id: number) => {
    const item = db.playlists.find((p) => p.id === id)
    if (!item) throw new ApiError('NOT_FOUND', '这个歌单不存在')
    return item
  }
  const canSee = (db: Database, p: Playlist) =>
    p.isPublic || current(db)?.id === p.creatorId || current(db)?.role === 'admin'
  const readableTrack = (db: Database, id: number) => {
    const t = track(db, id)
    const user = current(db)
    if (t.status !== 'approved' && user?.id !== t.uploaderId && user?.role !== 'admin')
      throw new ApiError('NOT_FOUND', '音乐不存在或暂未公开')
    return t
  }
  const ownList = (db: Database, id: number) => {
    const u = auth(db)
    const p = list(db, id)
    if (!canSee(db, p)) throw new ApiError('NOT_FOUND', '歌单不存在或不可访问')
    if (u.id !== p.creatorId) throw new ApiError('FORBIDDEN', '只有创建者可以编辑这个歌单')
    return p
  }
  const person = (db: Database, id: number | null) => {
    const u = db.users.find((u) => u.id === id)
    return { id: u?.id ?? null, name: u ? u.nickname || u.username : '该用户已注销' }
  }
  const viewTrack = (db: Database, t: Track) => ({
    ...t,
    artists: db.artists.filter((a) => t.artistIds.includes(a.id)),
    album: db.albums.find((a) => a.id === t.albumId) ?? null,
    tags: db.tags.filter((g) => t.tagIds.includes(g.id)),
    uploader: person(db, t.uploaderId),
    canEdit: !!current(db) && current(db)?.id === t.uploaderId,
  })
  const viewList = (db: Database, p: Playlist) => ({
    ...p,
    creator: person(db, p.creatorId),
    favoriteCount: db.favorites.filter((f) => f.playlistId === p.id).length,
    isFavorite: db.favorites.some((f) => f.playlistId === p.id && f.userId === current(db)?.id),
    canEdit: current(db)?.id === p.creatorId,
    canDelete: current(db)?.id === p.creatorId || current(db)?.role === 'admin',
    visibleTrackCount: p.entries.filter((e) =>
      db.tracks.some((t) => t.id === e.trackId && t.status === 'approved'),
    ).length,
  })
  const viewComment = (db: Database, c: Database['comments'][number]) => ({
    ...c,
    author: person(db, c.userId),
    canDelete: !!current(db) && (current(db)?.id === c.userId || current(db)?.role === 'admin'),
  })
  const wait = async <T>(op: () => T | Promise<T>): Promise<T> => {
    if (latency) await new Promise((r) => setTimeout(r, latency))
    return structuredClone(await op())
  }
  const digest = async (value: string) =>
    Array.from(
      new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value))),
    )
      .map((n) => n.toString(16).padStart(2, '0'))
      .join('')
  const nextId = (items: { id: number }[]) => Math.max(0, ...items.map((x) => x.id)) + 1
  const requiredName = (v: string, max: number) => {
    const s = v.trim()
    if (!s || s.length > max) fail(`名称需为 1–${max} 个字符`)
    return s
  }
  const validateDraft = (db: Database, input: TrackDraft) => {
    const title = requiredName(input.title, 100)
    if (
      input.artistIds.some((id) => !db.artists.some((a) => a.id === id)) ||
      input.tagIds.some((id) => !db.tags.some((t) => t.id === id))
    )
      fail('请选择有效的歌手和标签')
    if (input.albumId !== null && !db.albums.some((a) => a.id === input.albumId))
      fail('请选择有效的专辑')
    if (
      new Set(input.artistIds).size !== input.artistIds.length ||
      new Set(input.tagIds).size !== input.tagIds.length
    )
      fail('歌手或标签不能重复')
    if (
      input.file &&
      (!/\.(mp3|wav|flac)$/i.test(input.file.name) ||
        input.file.size > 50 * 1024 * 1024 ||
        input.file.size === 0)
    )
      fail('支持 MP3、FLAC、WAV，文件需大于 0 且不超过 50 MiB')
    return title
  }
  return {
    getMe: () => wait(() => current(read())),
    login: (username, password) =>
      wait(async () => {
        const db = read()
        const u = db.users.find((u) => u.username === username.trim())
        const valid =
          u &&
          (db.demoCredentials[String(u.id)]
            ? db.demoCredentials[String(u.id)] === (await digest(password))
            : password === 'demo1234')
        if (!u || !valid) throw new ApiError('UNAUTHENTICATED', '演示账号或密码不正确')
        storage.setItem(SESSION_KEY, String(u.id))
        return u
      }),
    register: (input) =>
      wait(async () => {
        const db = read()
        const username = input.username.trim()
        const email = input.email.trim()
        if (
          [...username].length < 1 ||
          [...username].length > 7 ||
          /[\s\u0000-\u001f\u007f]/u.test(username)
        )
          fail('用户名为 1–7 个字符，不能含空白或控制字符', 'username')
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 50)
          fail('请填写有效邮箱，最多 50 个字符', 'email')
        if (input.password.length < 8 || input.password.length > 128)
          fail('密码需为 8–128 个字符', 'password')
        if (input.nickname.length > 50) fail('昵称最多 50 个字符', 'nickname')
        if (db.users.some((u) => u.username.toLowerCase() === username.toLowerCase()))
          throw new ApiError('CONFLICT', '用户名已被使用')
        if (db.users.some((u) => u.email.toLowerCase() === email.toLowerCase()))
          throw new ApiError('CONFLICT', '邮箱已被使用')
        const u: User = {
          id: nextId(db.users),
          username,
          email,
          nickname: input.nickname.trim() || username,
          bio: '',
          role: 'user',
        }
        db.users.push(u)
        db.demoCredentials[String(u.id)] = await digest(input.password)
        save(db)
        return u
      }),
    logout: () =>
      wait(() => {
        storage.removeItem(SESSION_KEY)
      }),
    updateProfile: (nickname, bio) =>
      wait(() => {
        const db = read()
        const u = auth(db)
        if (nickname.length > 50 || bio.length > 2000) fail('昵称最多 50 字，简介最多 2000 字')
        u.nickname = nickname.trim()
        u.bio = bio.trim()
        save(db)
        return u
      }),
    getCatalog: () =>
      wait(() => {
        const db = read()
        return { artists: db.artists, albums: db.albums, tags: db.tags }
      }),
    getTracks: (query = {}) =>
      wait(() => {
        const db = read()
        const title = query.title?.toLowerCase() ?? ''
        const artist = query.artist?.toLowerCase() ?? ''
        const like = (value: string, q: string) =>
          new RegExp(
            q
              .split('')
              .map((c) =>
                c === '%' ? '.*' : c === '_' ? '.' : c.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'),
              )
              .join(''),
            'iu',
          ).test(value)
        const items = db.tracks
          .filter(
            (t) =>
              t.status === 'approved' &&
              like(t.title, title) &&
              (!artist ||
                db.artists.some((a) => t.artistIds.includes(a.id) && like(a.name, artist))) &&
              (!query.tagId || t.tagIds.includes(query.tagId)) &&
              (!query.artistId || t.artistIds.includes(query.artistId)) &&
              (!query.albumId || t.albumId === query.albumId) &&
              (!query.tagIds || query.tagIds.every((id) => t.tagIds.includes(id))),
          )
          .sort((a, b) => {
            if (query.sort === 'title') return a.title.localeCompare(b.title, 'zh-CN') || a.id - b.id
            if (query.sort === 'duration') return a.durationSeconds - b.durationSeconds || a.id - b.id
            if (query.sort === 'oldest') return a.createdAt.localeCompare(b.createdAt) || a.id - b.id
            return b.createdAt.localeCompare(a.createdAt) || b.id - a.id
          })
        const page = query.page ?? 1
        const pageSize = query.pageSize ?? 20
        if (
          !Number.isInteger(page) ||
          page < 1 ||
          !Number.isInteger(pageSize) ||
          pageSize < 1 ||
          pageSize > 100
        )
          fail('分页参数不合法')
        return {
          items: items.slice((page - 1) * pageSize, page * pageSize).map((t) => viewTrack(db, t)),
          page,
          pageSize,
          total: items.length,
        }
      }),
    getTrack: (id, scope = 'public') =>
      wait(() => {
        const db = read()
        const t = track(db, id)
        if (
          (scope === 'public' && t.status !== 'approved') ||
          (scope === 'owned' && auth(db).id !== t.uploaderId) ||
          (scope === 'admin' && auth(db).role !== 'admin')
        )
          throw new ApiError('NOT_FOUND', '音乐不存在或暂未公开')
        return viewTrack(db, t)
      }),
    getMyTracks: () =>
      wait(() => {
        const db = read()
        const u = auth(db)
        return db.tracks.filter((t) => t.uploaderId === u.id).map((t) => viewTrack(db, t))
      }),
    saveTrack: (input, id) =>
      wait(() => {
        const db = read()
        const u = auth(db)
        const title = validateDraft(db, input)
        let t: Track
        if (id !== undefined) {
          t = track(db, id)
          if (t.uploaderId !== u.id) throw new ApiError('FORBIDDEN', '只能编辑自己上传的音乐')
          if (input.file) fail('本版仅修改音乐资料，不支持替换音频')
        } else {
          if (!input.file) fail('请选择音频文件')
          t = {
            id: nextId(db.tracks),
            title,
            artistIds: [],
            tagIds: [],
            albumId: null,
            durationSeconds: input.durationSeconds ?? 1,
            audioUrl: '',
            uploaderId: u.id,
            status: 'pending',
            artwork: 'cloud',
            createdAt: new Date().toISOString(),
            reviewComment: null,
          }
          db.tracks.push(t)
        }
        Object.assign(t, {
          title,
          artistIds: input.artistIds,
          tagIds: input.tagIds,
          albumId: input.albumId,
          status: 'pending',
          reviewComment: null,
          review: null,
        })
        if (input.file) {
          t.audioUrl = ''
          t.durationSeconds = Math.max(1, Math.round(input.durationSeconds ?? 1))
        }
        save(db)
        return viewTrack(db, t)
      }),
    getPlaylists: () =>
      wait(() => {
        const db = read()
        return db.playlists
          .filter((p) => p.isPublic)
          .map((p) => viewList(db, p))
          .sort((a, b) => b.favoriteCount - a.favoriteCount || a.id - b.id)
      }),
    getPlaylist: (id) =>
      wait(() => {
        const db = read()
        const p = list(db, id)
        if (!canSee(db, p)) throw new ApiError('NOT_FOUND', '歌单不存在或不可访问')
        return {
          playlist: viewList(db, p),
          tracks: [...p.entries]
            .sort((a, b) => a.position - b.position)
            .flatMap((e) => {
              const t = db.tracks.find((t) => t.id === e.trackId && t.status === 'approved')
              return t ? [{ ...viewTrack(db, t), position: e.position }] : []
            }),
        }
      }),
    getMyPlaylists: () =>
      wait(() => {
        const db = read()
        const u = auth(db)
        return db.playlists.filter((p) => p.creatorId === u.id).map((p) => viewList(db, p))
      }),
    getFavorites: () =>
      wait(() => {
        const db = read()
        const u = auth(db)
        return db.favorites
          .filter((f) => f.userId === u.id)
          .flatMap((f) => {
            const p = db.playlists.find((p) => p.id === f.playlistId)
            return p && canSee(db, p) ? [viewList(db, p)] : []
          })
      }),
    createPlaylist: (name, description) =>
      wait(() => {
        const db = read()
        const u = auth(db)
        if (description.length > 2000) fail('简介最多 2000 字')
        const p: Playlist = {
          id: nextId(db.playlists),
          creatorId: u.id,
          name: requiredName(name, 100),
          description: description.trim(),
          isPublic: false,
          artwork: 'cloud',
          entries: [],
          createdAt: new Date().toISOString(),
        }
        db.playlists.push(p)
        save(db)
        return viewList(db, p)
      }),
    updatePlaylist: (id, input) =>
      wait(() => {
        const db = read()
        const p = ownList(db, id)
        if (input.description.length > 2000 || typeof input.isPublic !== 'boolean')
          fail('歌单资料不合法')
        Object.assign(p, {
          ...input,
          name: requiredName(input.name, 100),
          description: input.description.trim(),
        })
        save(db)
        return viewList(db, p)
      }),
    deletePlaylist: (id) =>
      wait(() => {
        const db = read()
        const u = auth(db)
        const p = list(db, id)
        if (p.creatorId !== u.id && u.role !== 'admin')
          throw new ApiError('FORBIDDEN', '无权删除这个歌单')
        db.playlists = db.playlists.filter((p) => p.id !== id)
        db.favorites = db.favorites.filter((f) => f.playlistId !== id)
        save(db)
      }),
    favoritePlaylist: (id) =>
      wait(() => {
        const db = read()
        const u = auth(db)
        const p = list(db, id)
        if (!p.isPublic) throw new ApiError('NOT_FOUND', '歌单不存在或不可访问')
        if (!db.favorites.some((f) => f.userId === u.id && f.playlistId === id))
          db.favorites.push({ userId: u.id, playlistId: id, createdAt: new Date().toISOString() })
        save(db)
      }),
    cancelFavorite: (id) =>
      wait(() => {
        const db = read()
        const u = auth(db)
        db.favorites = db.favorites.filter((f) => !(f.userId === u.id && f.playlistId === id))
        save(db)
      }),
    addPlaylistTrack: (id, trackId) =>
      wait(() => {
        const db = read()
        const p = ownList(db, id)
        const t = track(db, trackId)
        if (t.status !== 'approved') throw new ApiError('FORBIDDEN', '只能添加已通过审核的音乐')
        if (p.entries.some((e) => e.trackId === trackId))
          throw new ApiError('CONFLICT', '这首音乐已经在歌单里了')
        p.entries.push({ trackId, position: Math.max(0, ...p.entries.map((e) => e.position)) + 1 })
        save(db)
      }),
    removePlaylistTrack: (id, trackId) =>
      wait(() => {
        const db = read()
        const p = ownList(db, id)
        p.entries = p.entries.filter((e) => e.trackId !== trackId)
        save(db)
      }),
    movePlaylistTrack: (id, trackId, direction) =>
      wait(() => {
        const db = read()
        const p = ownList(db, id)
        const sorted = [...p.entries].sort((a, b) => a.position - b.position)
        const i = sorted.findIndex((e) => e.trackId === trackId)
        const a = sorted[i]
        const b = sorted[i + direction]
        if (!a || !b) fail('已经到达歌单边界')
        ;[a.position, b.position] = [b.position, a.position]
        save(db)
      }),
    getComments: (trackId) =>
      wait(() => {
        const db = read()
        readableTrack(db, trackId)
        return db.comments
          .filter((c) => c.trackId === trackId)
          .sort((a, b) => a.createdAt.localeCompare(b.createdAt) || a.id - b.id)
          .map((c) => viewComment(db, c))
      }),
    addComment: (trackId, content) =>
      wait(() => {
        const db = read()
        const u = auth(db)
        const t = track(db, trackId)
        if (t.status !== 'approved') throw new ApiError('FORBIDDEN', '只能评论已通过审核的音乐')
        if (!content.trim() || content.length > 1000) fail('评论需为 1–1000 个字符')
        const c = {
          id: nextId(db.comments),
          userId: u.id,
          trackId,
          content: content.trim(),
          createdAt: new Date().toISOString(),
        }
        db.comments.push(c)
        save(db)
        return viewComment(db, c)
      }),
    deleteComment: (id) =>
      wait(() => {
        const db = read()
        const u = auth(db)
        const c = db.comments.find((c) => c.id === id)
        if (!c) throw new ApiError('NOT_FOUND', '评论不存在')
        if (c.userId !== u.id && u.role !== 'admin')
          throw new ApiError('FORBIDDEN', '只能删除自己的评论')
        db.comments = db.comments.filter((c) => c.id !== id)
        save(db)
      }),
    getAdminOverview: () =>
      wait(() => {
        const db = read()
        if (auth(db).role !== 'admin') throw new ApiError('FORBIDDEN', '此页面需要管理员身份')
        return {
          tracks: db.tracks.map((t) => viewTrack(db, t)),
          users: db.users.map((u) => person(db, u.id)),
          catalog: { artists: db.artists, albums: db.albums, tags: db.tags },
        }
      }),
    resetDemo: () =>
      wait(() => {
        save(createSeed())
        storage.removeItem(SESSION_KEY)
      }),
  }
}
