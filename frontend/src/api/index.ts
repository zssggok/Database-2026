import { createClient, HttpError, uploadWithProgress, type Fetcher } from './client'
import { createMockTransport } from '../mocks/transport'
import type {
  AlbumDto,
  ArtistDto,
  CommentDto,
  FavoriteDto,
  HotPlaylistDto,
  PlaylistDto,
  PlaylistTrackDto,
  TagDto,
  TrackDto,
  UploadStatsDto,
  UserDto,
  WirePage,
} from './contracts'
import type { Artwork, CommentView, MusicApi, PlaylistView, TrackView, User } from '../types'

export const isMock = import.meta.env.VITE_API_MODE !== 'http'
export const privateSite = import.meta.env.VITE_PRIVATE_SITE === 'true'
const mock = isMock ? createMockTransport(window.localStorage) : null
const base = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
const origin = new URL(base, window.location.origin).origin
let clearAdapterUser: (() => void) | null = null
const client = createClient(mock?.fetcher ?? window.fetch.bind(window), base, () => {
  clearAdapterUser?.()
  window.dispatchEvent(new Event('shiyin:auth-required'))
}, mock ? undefined : uploadWithProgress)

export function createMusicAdapter(
  fetcher: Fetcher,
  options: {
    base?: string
    resolveAudio?: (url: string) => string
    reset?: () => Promise<void>
  } = {},
): MusicApi {
  let clear: (() => void) | null = null
  const result = adapt(
    createClient(fetcher, options.base || '/api/v1', () => clear?.()),
    options.resolveAudio || ((url) => url),
    options.reset,
    (fn) => {
      clear = fn
    },
  )
  return result
}
function adapt(
  http: ReturnType<typeof createClient>,
  resolveAudio: (url: string) => string,
  reset?: () => Promise<void>,
  registerClear?: (fn: () => void) => void,
): MusicApi {
  let user: User | null = null
  registerClear?.(() => {
    user = null
  })
  const toUser = (u: UserDto): User => ({
    id: u.id,
    username: u.username,
    email: u.email,
    nickname: u.nickname || '',
    bio: u.bio || '',
    role: u.role,
  })
  const artwork = (id: number): Artwork =>
    (['cloud', 'ocean', 'sun', 'mountain', 'moon', 'city'] as const)[(id - 1) % 6] || 'cloud'
  const toTrack = (t: TrackDto): TrackView => ({
    id: t.id,
    title: t.name,
    artists: t.artists.map((a) => ({ ...a, bio: '' })),
    artistIds: t.artists.map((a) => a.id),
    album: t.album ? { ...t.album, artistIds: [] } : null,
    albumId: t.album?.id ?? null,
    tags: t.tags,
    tagIds: t.tags.map((g) => g.id),
    uploader: { id: t.uploader.id, name: t.uploader.display_name },
    uploaderId: t.uploader.id,
    durationSeconds: t.duration_seconds,
    status: t.status,
    audioUrl: t.audio_url || t.preview_url ? resolveAudio(t.audio_url || t.preview_url!) : '',
    coverUrl: t.cover_url ? resolveAudio(t.cover_url) : undefined,
    createdAt: t.created_at,
    review: t.review ?? null,
    reviewComment: t.review?.comment ?? null,
    canEdit: !!user && user.id === t.uploader.id,
    artwork: artwork(t.album?.id ?? t.id),
  })
  const toList = (p: PlaylistDto): PlaylistView => ({
    id: p.id,
    name: p.name,
    description: p.bio || '',
    isPublic: p.is_public,
    creatorId: p.creator.id || 0,
    creator: { id: p.creator.id, name: p.creator.display_name },
    coverUrl: p.cover_url ? resolveAudio(p.cover_url) : undefined,
    createdAt: p.created_at,
    entries: [],
    artwork: artwork(p.id),
    favoriteCount: p.favorite_count ?? null,
    visibleTrackCount: p.visible_track_count ?? null,
    isFavorite: p.is_favorited ?? false,
    canEdit: p.can_edit ?? user?.id === p.creator.id,
    canDelete: p.can_delete ?? (!!user && (user.id === p.creator.id || user.role === 'admin')),
  })
  const toComment = (c: CommentDto, trackId: number): CommentView => ({
    id: c.id,
    trackId,
    userId: c.author.id,
    author: { id: c.author.id, name: c.author.display_name },
    content: c.content,
    createdAt: c.created_at,
    canDelete: c.can_delete,
  })
  async function all<T>(path: string): Promise<T[]> {
    const result: T[] = []
    let page = 1
    while (page <= 1000) {
      const data = await http.request<WirePage<T>>(
        `${path}${path.includes('?') ? '&' : '?'}page=${page}&page_size=100`,
      )
      result.push(...data.items)
      if (page >= data.pagination.total_pages) return result
      page++
    }
    throw new HttpError('列表过大，请缩小筛选范围', 0, 'PAGINATION_LIMIT')
  }
  return {
    adminRequest<T>(path: string, options = {}) {
      return http.request<T>(`/admin${path}`, options)
    },
    async deleteAccount(password) {
      await http.request('/me', { method: 'DELETE', body: { current_password: password } })
      user = null
    },
    async getMe() {
      try {
        const data = await http.request<{ user: UserDto }>('/me')
        user = toUser(data.user)
        return user
      } catch (error) {
        if (error instanceof HttpError && error.code === 'AUTH_REQUIRED') {
          user = null
          return null
        }
        throw error
      }
    },
    async login(username, password) {
      const data = await http.request<{ user: UserDto }>('/auth/login', {
        method: 'POST',
        body: { username, password },
      })
      user = toUser(data.user)
      return user
    },
    async register(input) {
      const data = await http.request<{ user: UserDto }>('/auth/register', {
        method: 'POST',
        body: {
          username: input.username,
          email: input.email,
          password: input.password,
          nickname: input.nickname.trim() || null,
        },
      })
      return toUser(data.user)
    },
    async logout() {
      await http.request('/auth/logout', { method: 'POST' })
      user = null
    },
    async updateProfile(nickname, bio) {
      const data = await http.request<{ user: UserDto }>('/me/profile', {
        method: 'PUT',
        body: { nickname: nickname.trim() || null, bio: bio.trim() || null },
      })
      user = toUser(data.user)
      return user
    },
    async getCatalog() {
      const [artists, albums, tags] = await Promise.all([
        all<ArtistDto>('/artists'),
        all<AlbumDto>('/albums'),
        all<TagDto>('/tags'),
      ])
      return {
        artists: artists.map((a) => ({ id: a.id, name: a.name, bio: a.bio || '' })),
        albums: albums.map((a) => ({
          id: a.id,
          name: a.name,
          artistIds: a.artists.map((x) => x.id),
          bio: a.bio,
          releaseDate: a.release_date,
        })),
        tags: tags.map((t) => ({ id: t.id, name: t.name, description: t.description })),
      }
    },
    async getTracks(query = {}) {
      const q = new URLSearchParams({
        page: String(query.page || 1),
        page_size: String(query.pageSize || 20),
      })
      if (query.title) q.set('name', query.title)
      if (query.artist) q.set('artist', query.artist)
      if (query.tagId) q.set('tag_id', String(query.tagId))
      if (query.tagIds?.length) q.set('tag_ids', query.tagIds.join(','))
      if (query.artistId) q.set('artist_id', String(query.artistId))
      if (query.albumId) q.set('album_id', String(query.albumId))
      if (query.sort) q.set('sort', query.sort)
      const data = await http.request<WirePage<TrackDto>>(`/tracks?${q}`)
      return {
        items: data.items.map(toTrack),
        page: data.pagination.page,
        pageSize: data.pagination.page_size,
        total: data.pagination.total,
      }
    },
    async getArtist(id) {
      const { artist } = await http.request<{ artist: ArtistDto }>(`/artists/${id}`)
      return { id: artist.id, name: artist.name, bio: artist.bio || '' }
    },
    async getAlbum(id) {
      const { album } = await http.request<{ album: AlbumDto }>(`/albums/${id}`)
      return { id: album.id, name: album.name, bio: album.bio, releaseDate: album.release_date, artistIds: album.artists.map(({ id }) => id) }
    },
    async getTrack(id, scope = 'public') {
      const path = scope === 'owned' ? '/me' : scope === 'admin' ? '/admin' : ''
      return toTrack((await http.request<{ track: TrackDto }>(`${path}/tracks/${id}`)).track)
    },
    async getMyTracks() {
      return (await all<TrackDto>('/me/tracks')).map(toTrack)
    },
    async saveTrack(draft, id, onUploadProgress) {
      if (id !== undefined)
        return toTrack(
          (
            await http.request<{ track: TrackDto }>(`/tracks/${id}`, {
              method: 'PUT',
              body: {
                name: draft.title,
                album_id: draft.albumId,
                artist_ids: draft.artistIds,
                tag_ids: draft.tagIds,
              },
            })
          ).track,
        )
      if (!draft.file) throw new HttpError('请选择音频文件', 400, 'VALIDATION_ERROR')
      const form = new FormData()
      form.append('audio', draft.file)
      form.append('name', draft.title)
      form.append('artist_ids', JSON.stringify(draft.artistIds))
      form.append('tag_ids', JSON.stringify(draft.tagIds))
      if (draft.albumId !== null) form.append('album_id', String(draft.albumId))
      return toTrack(
        (await http.request<{ track: TrackDto }>('/tracks', { method: 'POST', body: form, onUploadProgress })).track,
      )
    },
    async getPlaylists(limit?: number) {
      const hot = await http.request<{ items: HotPlaylistDto[] }>('/playlists/hot')
      const targets = limit ? hot.items.slice(0, limit) : hot.items
      const settled = await Promise.allSettled(
        targets.map(async (h) => ({
          ...toList((await http.request<{ playlist: PlaylistDto }>(`/playlists/${h.id}`)).playlist),
          favoriteCount: h.favorite_count,
        })),
      )
      const items: PlaylistView[] = []
      let firstError: unknown = null
      for (const result of settled) {
        if (result.status === 'fulfilled') items.push(result.value)
        else if (
          !(result.reason instanceof HttpError && result.reason.status === 404) &&
          firstError === null
        )
          firstError = result.reason
      }
      if (!items.length && firstError) throw firstError
      return items
    },
    async getPlaylist(id) {
      const [detail, entries] = await Promise.all([
        http.request<{ playlist: PlaylistDto }>(`/playlists/${id}`),
        all<PlaylistTrackDto>(`/playlists/${id}/tracks`),
      ])
      const p = toList(detail.playlist)
      p.entries = entries.map((e) => ({ trackId: e.track.id, position: e.position }))
      p.visibleTrackCount = entries.length
      return {
        playlist: p,
        tracks: entries.map((e) => ({ ...toTrack(e.track), position: e.position })),
      }
    },
    async getMyPlaylists() {
      return (await all<PlaylistDto>('/me/playlists')).map(toList)
    },
    async getFavorites() {
      return (await all<FavoriteDto>('/me/favorites')).map((f) => ({
        ...toList(f.playlist),
        favoritedAt: f.favorited_at,
        isFavorite: true,
      }))
    },
    async createPlaylist(name, description) {
      return toList(
        (
          await http.request<{ playlist: PlaylistDto }>('/playlists', {
            method: 'POST',
            body: { name, bio: description.trim() || null },
          })
        ).playlist,
      )
    },
    async updatePlaylist(id, input) {
      return toList(
        (
          await http.request<{ playlist: PlaylistDto }>(`/playlists/${id}`, {
            method: 'PUT',
            body: {
              name: input.name,
              bio: input.description.trim() || null,
              is_public: input.isPublic,
            },
          })
        ).playlist,
      )
    },
    async deletePlaylist(id) {
      await http.request(`/playlists/${id}`, { method: 'DELETE' })
    },
    async favoritePlaylist(id) {
      await http.request(`/playlists/${id}/favorite`, { method: 'PUT' })
    },
    async cancelFavorite(id) {
      await http.request(`/playlists/${id}/favorite`, { method: 'DELETE' })
    },
    async addPlaylistTrack(id, trackId) {
      await http.request(`/playlists/${id}/tracks`, { method: 'POST', body: { track_id: trackId } })
    },
    async removePlaylistTrack(id, trackId) {
      await http.request(`/playlists/${id}/tracks/${trackId}`, { method: 'DELETE' })
    },
    async movePlaylistTrack(id, trackId, direction) {
      const { tracks } = await this.getPlaylist(id)
      const i = tracks.findIndex((t) => t.id === trackId)
      const b = tracks[i + direction]
      if (!b) throw new HttpError('已经到达歌单边界', 400, 'VALIDATION_ERROR')
      await http.request(`/playlists/${id}/tracks/swap`, {
        method: 'POST',
        body: { track_a_id: trackId, track_b_id: b.id },
      })
    },
    async changePlaylistTracks(id, action, ids, previous) {
      await http.request(`/playlists/${id}/tracks/batch`, {
        method: 'POST',
        body: { action, track_ids: ids, ...(previous ? { previous } : {}) },
      })
    },
    async getComments(trackId) {
      return (await all<CommentDto>(`/tracks/${trackId}/comments`)).map((c) =>
        toComment(c, trackId),
      )
    },
    async addComment(trackId, content) {
      return toComment(
        (
          await http.request<{ comment: CommentDto }>(`/tracks/${trackId}/comments`, {
            method: 'POST',
            body: { content },
          })
        ).comment,
        trackId,
      )
    },
    async deleteComment(id) {
      await http.request(`/comments/${id}`, { method: 'DELETE' })
    },
    async getAdminOverview() {
      const [tracks, users, catalog] = await Promise.all([
        all<TrackDto>('/admin/tracks'),
        all<UploadStatsDto>('/admin/statistics/uploads'),
        this.getCatalog(),
      ])
      return {
        tracks: tracks.map(toTrack),
        users: users.map((x) => ({ id: x.user.id, name: x.user.display_name })),
        catalog,
      }
    },
    async resetDemo() {
      if (!reset)
        throw new HttpError('当前连接真实服务，不支持重置演示数据', 403, 'PERMISSION_DENIED')
      await reset()
      user = null
    },
  }
}
export const api = adapt(
  client,
  (url) => (mock ? mock.resolveAudio(url) : new URL(url, origin).href),
  mock?.reset,
  (fn) => {
    clearAdapterUser = fn
  },
)
export { HttpError }
