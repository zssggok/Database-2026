<script setup lang="ts">
import AppIcon from './AppIcon.vue'
import CoverArt from './CoverArt.vue'
import { duration, statusNames, trackCover } from '../lib/format'
import { usePlayerStore } from '../stores/player'
import { useUiStore } from '../stores/ui'
import { useActions } from '../composables/useActions'
import type { TrackView } from '../types'
const props = defineProps<{
  items: (TrackView & { position?: number })[]
  editable?: boolean
  reorderable?: boolean
  selected?: number[]
  showStatus?: boolean
  showEdit?: boolean
  scope?: 'public' | 'owned' | 'admin'
}>()
const emit = defineEmits<{ move: [id: number, direction: -1 | 1]; remove: [id: number]; reorder: [from: number, to: number]; select: [id: number] }>()
let dragged: number | null = null
function drag(event: DragEvent, id: number) {
  dragged = id
  event.dataTransfer?.setData('text/plain', String(id))
  if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move'
}
function allowDrop(event: DragEvent) {
  if (props.reorderable && dragged !== null) event.preventDefault()
}
function drop(event: DragEvent, id: number) {
  if (!props.reorderable || dragged === null) return
  event.preventDefault()
  if (dragged !== id) emit('reorder', dragged, id)
  dragged = null
}
const player = usePlayerStore(),
  ui = useUiStore(),
  { requireAuth } = useActions()
function add(id: number) {
  if (requireAuth()) ui.trackToAdd = id
}
function path(t: TrackView) {
  return props.scope === 'owned' ? `/me/tracks/${t.id}` : `/tracks/${t.id}`
}
function queueTrack(track: TrackView, next: boolean, event: Event) {
  if (player.enqueue(track, next)) ui.notify(next ? '已设为下一首播放' : '已加入队尾')
  const menu = (event.currentTarget as HTMLButtonElement).closest('details')
  if (menu) {
    menu.open = false
    menu.querySelector('summary')?.focus()
  }
}
</script>
<template>
  <div class="track-list">
    <div class="track-head">
      <span>#</span><span>音乐</span><span class="artist-column">歌手 / 专辑</span
      ><span>{{ showStatus ? '状态' : '时长' }}</span
      ><span class="align-right">操作</span>
    </div>
    <div
      v-for="(t, i) in items"
      :key="t.id"
      class="track-row"
      :class="{ active: player.current?.id === t.id }"
      :data-track-id="t.id"
      @dragover="allowDrop"
      @drop="drop($event, t.id)"
    >
      <button
        v-if="!selected"
        class="track-number icon-button"
        :draggable="reorderable || undefined"
        @dragstart="reorderable ? drag($event, t.id) : $event.preventDefault()"
        @dragend="dragged = null"
        :aria-label="`播放 ${t.title}`"
        @click="player.play(t, items, scope || 'public')"
      >
        <span
          v-if="player.current?.id === t.id && player.playing"
          class="eq-bars"
          aria-hidden="true"
          ><i /><i /><i /></span
        ><span v-else class="row-index">{{ String(i + 1).padStart(2, '0') }}</span
        ><AppIcon class="row-play" name="Play" :size="16" />
      </button>
      <input v-else type="checkbox" :checked="selected.includes(t.id)" :aria-label="`选择 ${t.title}`" @change="emit('select', t.id)" />
      <div class="track-primary">
        <CoverArt :variant="t.artwork" :seed="trackCover(t)" :src="t.coverUrl" />
        <div class="truncate">
          <RouterLink :to="path(t)" class="track-title">{{ t.title }}</RouterLink><span
            class="track-subtitle"
            >{{ t.artists.map((a) => a.name).join(' / ') || '未填写歌手' }}</span
          >
        </div>
      </div>
      <div class="artist-column truncate">
        <span>{{ t.artists.map((a) => a.name).join(' / ') || '未填写歌手' }}</span><small>{{
          t.album?.name || '单曲'
        }}</small>
      </div>
      <span v-if="showStatus" class="status" :class="`status-${t.status}`">{{
        statusNames[t.status]
      }}</span><span v-else class="duration">{{ duration(t.durationSeconds) }}</span>
      <div class="row-actions">
        <template v-if="editable"
          ><button
            class="icon-button"
            :aria-label="`上移 ${t.title}`"
            :disabled="i === 0"
            @click="$emit('move', t.id, -1)"
          >
            <AppIcon name="ChevronUp" :size="17" /></button
          ><button
            class="icon-button"
            :aria-label="`下移 ${t.title}`"
            :disabled="i === items.length - 1"
            @click="$emit('move', t.id, 1)"
          >
            <AppIcon name="ChevronDown" :size="17" /></button
          ><button
            class="icon-button"
            :aria-label="`移除 ${t.title}`"
            @click="$emit('remove', t.id)"
          >
            <AppIcon name="X" :size="17" /></button></template
        ><template v-else
          ><RouterLink
            v-if="showEdit && t.canEdit"
            :to="`/upload/${t.id}`"
            class="icon-button"
            :aria-label="`编辑 ${t.title}`"
            ><AppIcon name="Pencil" :size="17" /></RouterLink
          ><button
            v-if="t.status === 'approved'"
            class="icon-button"
            :aria-label="`将 ${t.title} 加入歌单`"
            @click="add(t.id)"
          >
            <AppIcon name="ListPlus" :size="18" /></button
          ><RouterLink :to="path(t)" class="icon-button" :aria-label="`查看 ${t.title}`"
            ><AppIcon name="ChevronRight" :size="18" /></RouterLink
        ></template>
        <details v-if="t.status === 'approved' && player.current?.id !== t.id" class="track-queue-menu" name="track-queue-actions">
          <summary class="icon-button" :aria-label="`${t.title} 的播放队列操作`">
            <AppIcon name="ListMusic" :size="17" />
          </summary>
          <div class="track-queue-options">
            <button type="button" class="button ghost" :disabled="player.loading" @click="queueTrack(t, true, $event)">下一首播放</button>
            <button type="button" class="button ghost" :disabled="player.loading" @click="queueTrack(t, false, $event)">加入队尾</button>
          </div>
        </details>
      </div>
    </div>
  </div>
</template>

<style scoped>
.track-list:has(.track-queue-menu) :is(.track-head, .track-row) { grid-template-columns: 32px minmax(145px, 1.1fr) minmax(105px, 0.8fr) 64px 110px; }
.track-queue-menu { position: relative; }
.track-queue-menu summary { list-style: none; cursor: pointer; }
.track-queue-menu summary::-webkit-details-marker { display: none; }
.track-queue-options {
  position: absolute;
  z-index: 2;
  right: 0;
  display: grid;
  width: max-content;
  padding: 4px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  box-shadow: var(--shadow-float);
}
@media (max-width: 640px) {
  .track-list:has(.track-queue-menu) :is(.track-head, .track-row) { grid-template-columns: 24px minmax(0, 1fr) 55px 110px; }
}
</style>
