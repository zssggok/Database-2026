import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../api'
import { useUiStore } from './ui'
import { errorMessage } from '../lib/format'
import type { TrackView } from '../types'
export const usePlayerStore = defineStore('player', () => {
  const current = ref<TrackView | null>(null),
    queue = ref<TrackView[]>([]),
    playing = ref(false),
    time = ref(0),
    length = ref(0),
    volume = ref(0.65),
    command = ref(0),
    loading = ref(false)
  const accessMode = ref<'public' | 'owned' | 'admin'>('public')
  let request = 0
  async function play(
    t: TrackView,
    items: TrackView[] = [t],
    access: 'public' | 'owned' | 'admin' = 'public',
  ) {
    const call = ++request
    loading.value = true
    try {
      const resolved = await api.getTrack(t.id, access)
      if (call !== request) return
      if (!resolved.audioUrl) throw new Error('这段本地音频已不在当前会话中，请重新上传以试听')
      current.value = resolved
      queue.value = items
      accessMode.value = access
      time.value = 0
      length.value = resolved.durationSeconds
      command.value++
    } catch (e) {
      if (call === request) useUiStore().notify(errorMessage(e), 'error')
    } finally {
      if (call === request) loading.value = false
    }
  }
  function adjacent(offset: number) {
    if (!current.value || !queue.value.length) return
    const i = queue.value.findIndex((t) => t.id === current.value?.id)
    const target = queue.value[(i + offset + queue.value.length) % queue.value.length]
    if (target) void play(target, queue.value, accessMode.value)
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
    accessMode,
    play,
    adjacent,
  }
})
