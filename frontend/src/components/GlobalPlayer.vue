<script setup lang="ts">
import { computed, ref, watch, nextTick, onBeforeUnmount, onMounted } from 'vue'
import { usePlayerStore } from '../stores/player'
import { useAuthStore } from '../stores/auth'
import { useUiStore } from '../stores/ui'
import { ambientStyle, duration, trackCover } from '../lib/format'
import { api, privateSite } from '../api'
import AppIcon from './AppIcon.vue'
import CoverArt from './CoverArt.vue'
const player = usePlayerStore(),
  auth = useAuthStore(),
  ui = useUiStore(),
  audio = ref<HTMLAudioElement>(),
  queueOpen = ref(false)
const progressPercent = computed(() =>
  player.length > 0 ? `${Math.min(100, Math.max(0, (player.time / player.length) * 100))}%` : '0%',
)
const volumePercent = computed(() => `${Math.round(Math.min(1, Math.max(0, player.volume)) * 100)}%`)
watch(
  () => player.command,
  async (command) => {
    await nextTick()
    if (command !== player.command || !player.current) return
    try {
      if (audio.value) {
        audio.value.load()
        audio.value.volume = player.volume
        if (player.autoplay) await audio.value.play()
      }
    } catch {
      if (command === player.command && player.current) {
        player.playing = false
        ui.notify('播放未能开始，请点击播放重试', 'info')
      }
    }
  },
)
watch(
  () => [auth.user?.id, auth.user?.role] as const,
  ([id, role], [previousId, previousRole]) => {
    if (id === previousId && role === previousRole) return
    if (privateSite && !id) {
      player.remember(true)
      audio.value?.pause()
      player.clearPlayback()
      return
    }
    if (player.accessMode !== 'public') audio.value?.pause()
    player.clearRestricted()
    if (privateSite && id && !previousId) void player.restoreLast()
  },
)
watch(() => ui.revision, async () => {
  const current=player.current, command=player.command
  if(!current)return
  try {
    const fresh=await api.getTrack(current.id,player.accessMode)
    if(player.command===command&&player.current?.id===current.id)player.current=fresh
  } catch {
    if(player.command===command&&player.current?.id===current.id){audio.value?.pause();player.current=null;player.queue=[]}
  }
})
watch(
  () => player.volume,
  (value) => {
    if (audio.value) audio.value.volume = value
  },
)
function toggle() {
  if (!audio.value || !player.current) {
    const first = player.queue[0]
    if (first) player.playQueued(first)
    else ui.notify('请先选择一首音乐', 'info')
    return
  }
  if (audio.value.paused) void audio.value.play().catch(() => ui.notify('音频暂不可播放', 'error'))
  else audio.value.pause()
}
function seek(seconds: number) {
  if (audio.value && Number.isFinite(audio.value.duration)) {
    audio.value.currentTime = Math.min(audio.value.duration, Math.max(0, seconds))
    player.time = audio.value.currentTime
  }
}
function ended() {
  player.remember(true, true)
  player.playing = false
  player.adjacent(1, true)
}
function loaded() {
  if (!audio.value) return
  player.length = audio.value.duration || 0
  if (player.resumeTime !== null) {
    if (Number.isFinite(audio.value.duration)) {
      audio.value.currentTime = Math.min(player.resumeTime, Math.max(0, audio.value.duration - 0.5))
    }
    player.time = audio.value.currentTime
    player.resumeTime = null
  }
}
function timeUpdated() {
  if (player.resumeTime !== null) return
  player.time = audio.value?.currentTime || 0
  player.remember()
}
function audioError() {
  player.playing = false
  ui.notify('音频暂不可播放，请重新获取音乐详情', 'error')
}
function savePosition() {
  player.remember(true)
}
onMounted(() => {
  player.setControls({ toggle, seek })
  window.addEventListener('pagehide', savePosition)
  if (!privateSite || auth.user) void player.restoreLast()
})
onBeforeUnmount(() => {
  player.setControls()
  window.removeEventListener('pagehide', savePosition)
  savePosition()
  audio.value?.pause()
})
</script>
<template>
  <footer
    class="player-bar"
    :class="{ 'has-track': !!player.current, 'is-playing': player.playing }"
    :style="ambientStyle(player.current?.artwork, trackCover(player.current))"
    aria-label="音乐播放器"
  >
    <audio
      ref="audio"
      :src="player.current?.audioUrl || undefined"
      preload="metadata"
      @timeupdate="timeUpdated"
      @loadedmetadata="loaded"
      @play="player.playing = true; player.remember(true)"
      @pause="player.remember(true); player.playing = false"
      @ended="ended"
      @error="audioError"
    />
    <div class="now-playing">
      <div class="player-cover-wrap"><CoverArt :variant="player.current?.artwork || 'cloud'" :seed="trackCover(player.current)" :src="player.current?.coverUrl" /></div>
      <RouterLink to="/now-playing" class="truncate" aria-label="打开正在播放页">
        <strong>{{ player.current?.title || '当前未播放' }}</strong><span>{{
          player.current?.artists.map((a) => a.name).join(' / ') || '选择一首音乐开始播放'
        }}</span>
      </RouterLink>
      <span v-if="player.playing" class="eq-bars player-eq" aria-hidden="true"
        ><i /><i /><i
      /></span>
      <AppIcon v-else class="player-note" name="AudioLines" />
    </div>
    <div class="playback">
      <div class="playback-buttons">
        <button
          class="icon-button"
          aria-label="上一首"
          :disabled="!player.current || player.loading"
          @click="player.adjacent(-1)"
        >
          <AppIcon name="SkipBack" :size="19" /></button
        ><button
          class="play-main"
          :aria-label="player.playing ? '暂停' : '播放'"
          :disabled="player.loading"
          @click="toggle"
        >
          <AppIcon
            :name="player.loading ? 'LoaderCircle' : player.playing ? 'Pause' : 'Play'"
            :class="{ spin: player.loading }"
            :size="20"
          /></button
        ><button
          class="icon-button"
          aria-label="下一首"
          :disabled="!player.current || player.loading"
          @click="player.adjacent(1)"
        >
          <AppIcon name="SkipForward" :size="19" />
        </button>
      </div>
      <button
        class="icon-button mobile-queue-toggle"
        aria-label="播放队列"
        :aria-expanded="queueOpen"
        @click="queueOpen = !queueOpen"
      >
        <AppIcon name="ListMusic" :size="18" />
      </button>
      <div class="progress-row">
        <span>{{ duration(player.time) }}</span><input
          type="range"
          aria-label="播放进度"
          min="0"
          :max="player.length || 1"
          :value="player.time"
          step="0.1"
          :style="{ '--fill': progressPercent }"
          :disabled="!player.current"
          @input="seek(Number(($event.target as HTMLInputElement).value))"
        /><span>{{ duration(player.length) }}</span>
      </div>
    </div>
    <div class="player-tools">
      <button
        class="icon-button"
        :aria-label="player.volume ? '静音' : '取消静音'"
        @click="player.volume = player.volume ? 0 : 0.65"
      >
        <AppIcon :name="player.volume ? 'Volume2' : 'VolumeX'" :size="19" /></button
      ><input
        v-model.number="player.volume"
        type="range"
        aria-label="音量"
        min="0"
        max="1"
        step="0.01"
        :style="{ '--fill': volumePercent }"
      /><span class="tool-divider" /><button
        class="icon-button"
        :class="{ selected: queueOpen }"
        aria-label="播放队列"
        :aria-expanded="queueOpen"
        @click="queueOpen = !queueOpen"
      >
        <AppIcon name="ListMusic" />
      </button>
    </div>
    <aside v-if="queueOpen" class="queue-panel" aria-label="播放队列">
      <div class="section-heading">
        <h3>
          播放队列 <span class="muted">{{ player.queue.length }}</span>
        </h3>
        <button class="icon-button" aria-label="关闭播放队列" @click="queueOpen = false">
          <AppIcon name="X" />
        </button>
      </div>
      <p v-if="!player.queue.length" class="muted">播放队列为空</p>
      <label class="queue-mode">播放模式
        <select v-model="player.mode">
          <option value="sequence">顺序播放</option>
          <option value="repeat-all">列表循环</option>
          <option value="repeat-one">单曲循环</option>
          <option value="shuffle">随机播放</option>
        </select>
      </label>
      <div v-for="(t, index) in player.queue" :key="t.id" class="queue-row">
        <button
          class="queue-item"
          :class="{ active: player.current?.id === t.id }"
          :aria-current="player.current?.id === t.id ? 'true' : undefined"
          :disabled="player.loading"
          @click="player.playQueued(t)"
        >
          <AppIcon :name="player.current?.id === t.id ? 'AudioLines' : 'Music2'" :size="17" />
          <span class="truncate">{{ t.title }}</span>
        </button>
        <button class="icon-button" :aria-label="`上移队列中的 ${t.title}`" :disabled="!index || player.loading" @click="player.moveQueued(t.id, -1)">
          <AppIcon name="ChevronUp" :size="16" />
        </button>
        <button class="icon-button" :aria-label="`下移队列中的 ${t.title}`" :disabled="index === player.queue.length - 1 || player.loading" @click="player.moveQueued(t.id, 1)">
          <AppIcon name="ChevronDown" :size="16" />
        </button>
        <button class="icon-button" :aria-label="`从队列移除 ${t.title}`" :disabled="player.current?.id === t.id || player.loading" @click="player.removeQueued(t.id)">
          <AppIcon name="X" :size="16" />
        </button>
      </div>
    </aside>
  </footer>
</template>

<style scoped>
.queue-panel {
  position: absolute;
  bottom: calc(100% + 10px);
}
.queue-row {
  display: flex;
  align-items: center;
}
.queue-mode { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 8px; }
.queue-item {
  min-width: 0;
  flex: 1;
}
.queue-item svg {
  flex-shrink: 0;
}
.mobile-queue-toggle {
  display: none;
}

@media (max-width: 640px) {
  .mobile-queue-toggle {
    display: inline-flex;
    grid-column: 3;
    grid-row: 1;
  }
  .player-bar {
    grid-template-columns: minmax(0, 1fr) auto auto;
    column-gap: 8px;
  }
  .queue-panel {
    display: block;
    width: min(350px, calc(100vw - 28px));
    max-height: min(440px, 55dvh);
  }
}
</style>
