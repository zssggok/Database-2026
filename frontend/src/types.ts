export type Role = 'user' | 'admin'
export type TrackStatus = 'pending' | 'approved' | 'rejected' | 'offline'
export type Artwork = 'cloud' | 'ocean' | 'moon' | 'mountain' | 'sun' | 'city'
export interface User {
  id: number
  username: string
  email: string
  nickname: string
  bio: string
  role: Role
}
export interface PersonRef {
  id: number | null
  name: string
}
export interface Artist {
  id: number
  name: string
  bio: string
}
export interface Album {
  id: number
  name: string
  artistIds: number[]
  bio?: string | null
  releaseDate?: string | null
}
export interface Tag {
  description?: string | null
  id: number
  name: string
}
export interface Track {
  id: number
  title: string
  artistIds: number[]
  albumId: number | null
  tagIds: number[]
  durationSeconds: number
  audioUrl: string
  uploaderId: number | null
  status: TrackStatus
  artwork: Artwork
  createdAt: string
  review?: {
    reviewer: { id: number | null; display_name: string }
    reviewed_at: string
    comment: string | null
  } | null
  reviewComment: string | null
}
export interface PlaylistEntry {
  trackId: number
  position: number
}
export interface Playlist {
  id: number
  creatorId: number
  name: string
  description: string
  isPublic: boolean
  artwork: Artwork
  entries: PlaylistEntry[]
  createdAt: string
}
export interface Comment {
  id: number
  userId: number | null
  trackId: number
  content: string
  createdAt: string
}
export interface Favorite {
  userId: number
  playlistId: number
  createdAt: string
}
export interface Database {
  version: 1
  users: User[]
  demoCredentials: Record<string, string>
  artists: Artist[]
  albums: Album[]
  tags: Tag[]
  tracks: Track[]
  playlists: Playlist[]
  comments: Comment[]
  favorites: Favorite[]
}
export interface Catalog {
  artists: Artist[]
  albums: Album[]
  tags: Tag[]
}
export interface TrackView extends Track {
  coverUrl?: string
  artists: Artist[]
  album: Album | null
  tags: Tag[]
  uploader: PersonRef
  canEdit: boolean
}
export interface PlaylistView extends Playlist {
  coverUrl?: string
  favoritedAt?: string
  creator: PersonRef
  favoriteCount: number | null
  isFavorite: boolean
  canEdit: boolean
  canDelete: boolean
  visibleTrackCount: number | null
}
export interface CommentView extends Comment {
  author: PersonRef
  canDelete: boolean
}
export interface PageResult<T> {
  items: T[]
  page: number
  pageSize: number
  total: number
}
export interface TrackQuery {
  title?: string
  artist?: string
  tagId?: number
  tagIds?: number[]
  artistId?: number
  albumId?: number
  sort?: 'newest' | 'oldest' | 'title' | 'duration'
  page?: number
  pageSize?: number
}
export interface TrackDraft {
  title: string
  artistIds: number[]
  albumId: number | null
  tagIds: number[]
  file?: File
  durationSeconds?: number
}
export interface AdminOverview {
  tracks: TrackView[]
  users: PersonRef[]
  catalog: Catalog
}
export interface MusicApi {
  adminRequest<T = unknown>(path: string, options?: { method?: string; body?: unknown }): Promise<T>
  deleteAccount(password: string): Promise<void>

  getMe(): Promise<User | null>
  login(username: string, password: string): Promise<User>
  register(input: {
    username: string
    email: string
    password: string
    nickname: string
  }): Promise<User>
  logout(): Promise<void>
  updateProfile(nickname: string, bio: string): Promise<User>
  getCatalog(): Promise<Catalog>
  getArtist(id: number): Promise<Artist>
  getAlbum(id: number): Promise<Album>
  getTracks(query?: TrackQuery): Promise<PageResult<TrackView>>
  getTrack(id: number, scope?: 'public' | 'owned' | 'admin'): Promise<TrackView>
  getMyTracks(): Promise<TrackView[]>
  saveTrack(draft: TrackDraft, id?: number, onUploadProgress?: (percent: number) => void): Promise<TrackView>
  getPlaylists(limit?: number): Promise<PlaylistView[]>
  getPlaylist(
    id: number,
  ): Promise<{ playlist: PlaylistView; tracks: (TrackView & { position: number })[] }>
  getMyPlaylists(): Promise<PlaylistView[]>
  getFavorites(): Promise<PlaylistView[]>
  createPlaylist(name: string, description: string): Promise<PlaylistView>
  updatePlaylist(
    id: number,
    input: { name: string; description: string; isPublic: boolean },
  ): Promise<PlaylistView>
  deletePlaylist(id: number): Promise<void>
  favoritePlaylist(id: number): Promise<void>
  cancelFavorite(id: number): Promise<void>
  addPlaylistTrack(id: number, trackId: number): Promise<void>
  removePlaylistTrack(id: number, trackId: number): Promise<void>
  movePlaylistTrack(id: number, trackId: number, direction: -1 | 1): Promise<void>
  changePlaylistTracks(id: number, action: 'add' | 'remove' | 'reorder', ids: number[], previous?: number[]): Promise<void>
  getComments(trackId: number): Promise<CommentView[]>
  addComment(trackId: number, content: string): Promise<CommentView>
  deleteComment(id: number): Promise<void>
  getAdminOverview(): Promise<AdminOverview>
  resetDemo(): Promise<void>
}
