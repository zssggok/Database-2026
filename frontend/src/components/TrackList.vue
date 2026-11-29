<script setup lang="ts">
import AppIcon from './AppIcon.vue'
import CoverArt from './CoverArt.vue'
import { duration, statusNames } from '../lib/format'
import { usePlayerStore } from '../stores/player'
import { useUiStore } from '../stores/ui'
import { useActions } from '../composables/useActions'
import type { TrackView } from '../types'
const props = defineProps<{
  items: (TrackView & { position?: number })[]
  editable?: boolean
  showStatus?: boolean
  showEdit?: boolean
  scope?: 'public' | 'owned' | 'admin'
}>()
defineEmits<{ move: [id: number, direction: -1 | 1]; remove: [id: number] }>()
const player = usePlayerStore(),
  ui = useUiStore(),
  { requireAuth } = useActions()
function add(id: number) {
  if (requireAuth()) ui.trackToAdd = id
}
function path(t: TrackView) {
  return props.scope === 'owned' ? `/me/tracks/${t.id}` : `/tracks/${t.id}`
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
    >
      <button
        class="track-number icon-button"
        :aria-label="`播放 ${t.title}`"
        @click="player.play(t, items, scope || 'public')"
      >
        <AppIcon v-if="player.current?.id === t.id && player.playing" name="AudioLines" /><span
          v-else
          class="row-index"
          >{{ String(i + 1).padStart(2, '0') }}</span
        ><AppIcon class="row-play" name="Play" :size="16" />
      </button>
      <div class="track-primary">
        <CoverArt :variant="t.artwork" />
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
      </div>
    </div>
  </div>
</template>
