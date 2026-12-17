import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { api, HttpError } from '../api'
import { useUiStore } from './ui'
import { errorMessage } from '../lib/format'
import type { TrackView } from '../types'

type Access = 'public' | 'owned' | 'admin'
type QueueTrack = TrackView & { playbackAccess: Access }
type PlaybackMode = 'sequence' | 'repeat-all' | 'repeat-one' | 'shuffle'
interface SavedPlayback {
  id: number
  time: number
}
const preferenceKey = 'shiyin.player.preferences'
const modes: PlaybackMode[] = ['sequence', 'repeat-all', 'repeat-one', 'shuffle']
function savedPlayback(value: unknown): SavedPlayback | null {
  if (!value || typeof value !== 'object') return null
  const { id, time } = value as Partial<SavedPlayback>
  if (typeof id !== 'number' || !Number.isSafeInteger(id) || id <= 0) return null
  if (typeof time !== 'number' || !Number.isFinite(time) || time < 0) return null
  return { id, time }
}
function readPreferences() {
  try {
    const stored = JSON.parse(localStorage.getItem(preferenceKey) || '{}')
    const legacy = Array.isArray(stored.recent)
    return {
      mode: modes.includes(stored.mode) ? (stored.mode as PlaybackMode) : ('repeat-all' as const),
      volume: typeof stored.volume === 'number' && Number.isFinite(stored.volume)
        ? Math.min(1, Math.max(0, stored.volume)) : 0.65,
      lastPlayback: savedPlayback(stored.lastPlayback) ??
        (legacy ? (stored.recent as unknown[]).map(savedPlayback).find(Boolean) ?? null : null),
      legacy,
    }
  } catch {
    return { mode: 'repeat-all' as const, volume: 0.65, lastPlayback: null, legacy: false }
  }
}

export const usePlayerStore = defineStore('player', () => {
  const preferences = readPreferences()
  const current = ref<TrackView | null>(null),
    queue = ref<QueueTrack[]>([]),
    playing = ref(false),
    time = ref(0),
    length = ref(0),
    volume = ref(preferences.volume),
    command = ref(0),
    loading = ref(false)
  const accessMode = ref<Access>('public')
  const mode = ref<PlaybackMode>(preferences.mode)
  const resumeTime = ref<number | null>(null)
  const autoplay = ref(true)
  let lastPlayback = preferences.lastPlayback
  let controls: { toggle: () => void; seek: (seconds: number) => void } | undefined
  function setControls(media?: typeof controls) {
    controls = media
  }
  function togglePlayback() {
    controls?.toggle()
  }
  function seekTo(seconds: number) {
    controls?.seek(seconds)
  }
  let savedAt = 0
  let request = 0
  let requestedAccess: Access = 'public'
  async function play(t: TrackView, items: TrackView[] = [t], access: Access = 'public') {
    await start(
      t,
      access,
      items.map((item) => ({ ...item, playbackAccess: access })),
    )
  }
  async function start(
    t: Pick<TrackView, 'id'>,
    access: Access,
    items?: QueueTrack[],
  ) {
    remember(true)
    const call = ++request
    requestedAccess = access
    loading.value = true
    try {
      const resolved = await api.getTrack(t.id, access)
      if (call !== request) return
      if (!resolved.audioUrl) throw new Error('这段本地音频已不在当前会话中，请重新上传以试听')
      activate(resolved, access, items)
    } catch (e) {
      if (call === request) useUiStore().notify(errorMessage(e), 'error')
    } finally {
      if (call === request) loading.value = false
    }
  }
  function activate(track: TrackView, access: Access, items?: QueueTrack[], saved?: SavedPlayback) {
    playing.value = false
    current.value = track
    if (items) queue.value = items
    accessMode.value = access
    length.value = track.durationSeconds
    resumeTime.value = saved ? Math.min(saved.time, Math.max(0, length.value - 0.5)) : null
    time.value = resumeTime.value ?? 0
    autoplay.value = !saved
    if (!saved && track.status === 'approved') {
      lastPlayback = { id: track.id, time: 0 }
      savePreferences()
    }
    command.value++
  }
  function playQueued(track: QueueTrack) {
    if (!loading.value) void start(track, track.playbackAccess)
  }
  function adjacent(offset: number, automatic = false) {
    if (!current.value || !queue.value.length) return
    if (automatic && mode.value === 'repeat-one') {
      const playingTrack = queue.value.find(({ id }) => id === current.value?.id)
      if (playingTrack) playQueued(playingTrack)
      return
    }
    if (mode.value === 'shuffle' && queue.value.length > 1) {
      const candidates = queue.value.filter(({ id }) => id !== current.value?.id)
      const choice = candidates[Math.floor(Math.random() * candidates.length)]
      if (choice) playQueued(choice)
      return
    }
    const i = queue.value.findIndex((t) => t.id === current.value?.id)
    if (
      automatic &&
      ((mode.value === 'sequence' && i === queue.value.length - 1) ||
        (queue.value.length === 1 && mode.value === 'shuffle'))
    )
      return
    const target = queue.value[(i + offset + queue.value.length) % queue.value.length]
    if (target) playQueued(target)
  }
  function savePreferences() {
    try {
      localStorage.setItem(
        preferenceKey,
        JSON.stringify({ volume: volume.value, mode: mode.value, lastPlayback }),
      )
    } catch {
      /* Playback runs without storage. */
    }
  }
  function remember(force = false, ended = false) {
    const track = current.value
    if (
      !track ||
      track.status !== 'approved' ||
      resumeTime.value !== null ||
      (!playing.value && lastPlayback?.id !== track.id)
    )
      return
    if (!force && Date.now() - savedAt < 5000) return
    const position = ended || time.value >= length.value - 0.5
      ? 0 : Math.round(Math.max(0, time.value) * 10) / 10
    lastPlayback = { id: track.id, time: position }
    savedAt = Date.now()
    savePreferences()
  }
  async function restoreLast() {
    const saved = lastPlayback
    if (!saved || current.value || loading.value) return
    const call = ++request
    try {
      const track = await api.getTrack(saved.id)
      if (call !== request) return
      if (!track.audioUrl) {
        lastPlayback = null
        savePreferences()
        return
      }
      const remaining = queue.value.filter(({ id }) => id !== track.id)
      activate(track, 'public', [{ ...track, playbackAccess: 'public' }, ...remaining], saved)
    } catch (error) {
      if (call === request && error instanceof HttpError && error.status === 404) {
        lastPlayback = null
        savePreferences()
      }
    }
  }
  if (preferences.legacy) savePreferences()
  watch([mode, volume], savePreferences)
  function enqueue(track: TrackView, next: boolean) {
    if (loading.value || track.status !== 'approved' || track.id === current.value?.id) return false
    const items = queue.value.filter(({ id }) => id !== track.id)
    const position = next ? items.findIndex(({ id }) => id === current.value?.id) + 1 : items.length
    items.splice(position, 0, { ...track, playbackAccess: 'public' })
    queue.value = items
    return true
  }
  function moveQueued(id: number, offset: -1 | 1) {
    if (loading.value) return
    const index = queue.value.findIndex((track) => track.id === id)
    const target = index + offset
    if (index < 0 || target < 0 || target >= queue.value.length) return
    const items = queue.value.slice()
    const [track] = items.splice(index, 1)
    items.splice(target, 0, track!)
    queue.value = items
  }
  function removeQueued(id: number) {
    if (!loading.value && current.value?.id !== id) {
      queue.value = queue.value.filter((track) => track.id !== id)
    }
  }
  function clearRestricted() {
    if (loading.value && requestedAccess !== 'public') {
      request++
      loading.value = false
    }
    if (accessMode.value !== 'public') {
      current.value = null
      playing.value = false
      time.value = 0
      length.value = 0
      resumeTime.value = null
      accessMode.value = 'public'
    }
    queue.value = queue.value.filter((track) => track.playbackAccess === 'public')
  }
  function clearPlayback() {
    request++
    loading.value = false
    current.value = null
    queue.value = []
    playing.value = false
    time.value = 0
    length.value = 0
    resumeTime.value = null
    accessMode.value = 'public'
  }
  return {
    current,
    queue,
    playing,
    time,
    length,
    volume,
    command,
    loading,
    mode,
    resumeTime,
    autoplay,
    setControls,
    togglePlayback,
    seekTo,
    accessMode,
    play,
    playQueued,
    adjacent,
    enqueue,
    moveQueued,
    removeQueued,
    clearRestricted,
    clearPlayback,
    remember,
    restoreLast,
  }
})
