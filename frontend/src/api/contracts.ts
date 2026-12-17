import type { Role, TrackStatus } from '../types'
export interface FieldError {
  field: string
  code: string
  message: string
}
export interface Envelope<T> {
  code: string
  message: string
  data: T
  errors: FieldError[]
  request_id: string
}
export interface Pagination {
  page: number
  page_size: number
  total: number
  total_pages: number
}
export interface WirePage<T> {
  items: T[]
  pagination: Pagination
}
export interface UserDto {
  id: number
  username: string
  email: string
  nickname: string | null
  bio: string | null
  role: Role
  created_at: string
  updated_at: string
}
export interface UserRefDto {
  id: number | null
  display_name: string
}
export interface RefDto {
  id: number
  name: string
}
export interface ArtistDto extends RefDto {
  bio: string | null
  created_at: string
}
export interface AlbumDto extends RefDto {
  bio: string | null
  release_date: string | null
  artists: RefDto[]
  created_at: string
}
export interface TagDto extends RefDto {
  description: string | null
}
export interface TrackDto {
  cover_url?: string
  id: number
  name: string
  duration_seconds: number
  artists: RefDto[]
  album: RefDto | null
  tags: RefDto[]
  uploader: UserRefDto
  status: TrackStatus
  created_at: string
  updated_at?: string
  audio_url?: string
  preview_url?: string
  review?: { reviewer: UserRefDto; reviewed_at: string; comment: string | null } | null
}
export interface PlaylistDto {
  cover_url?: string | null
  favorite_count?: number | null
  visible_track_count?: number
  id: number
  name: string
  bio: string | null
  is_public: boolean
  creator: UserRefDto
  created_at: string
  updated_at: string
  is_favorited?: boolean
  can_edit?: boolean
  can_delete?: boolean
}
export interface PlaylistTrackDto {
  position: number
  track: TrackDto
}
export interface CommentDto {
  id: number
  content: string
  author: UserRefDto
  created_at: string
  can_delete: boolean
}
export interface HotPlaylistDto {
  id: number
  name: string
  favorite_count: number
}
export interface FavoriteDto {
  playlist: PlaylistDto
  favorited_at: string
}
export interface UploadStatsDto {
  user: UserRefDto
  counts: Record<TrackStatus | 'total', number>
}
