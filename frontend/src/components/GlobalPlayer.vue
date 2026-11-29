<script setup lang="ts">
import { ref, watch, nextTick, onBeforeUnmount } from 'vue'
import { usePlayerStore } from '../stores/player'
import { useAuthStore } from '../stores/auth'
import { useUiStore } from '../stores/ui'
import { duration } from '../lib/format'
import { api } from '../api'
import AppIcon from './AppIcon.vue'
import CoverArt from './CoverArt.vue'
const player = usePlayerStore(),
  ui = useUiStore(),
  audio = ref<HTMLAudioElement>(),
  queueOpen = ref(false)
watch(
  () => player.command,
  async () => {
    await nextTick()
    try {
      if (audio.value) {
        audio.value.load()
        audio.value.volume = player.volume
        await audio.value.play()
      }
    } catch {
      player.playing = false
      ui.notify('播放未能开始，请点击播放重试', 'info')
    }
  },
)
watch(
  () => useAuthStore().user,
  (user) => {
    if (!user && player.accessMode !== 'public') {
      audio.value?.pause()
      player.current = null
      player.queue = []
    }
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
    ui.notify('先挑选一首喜欢的音乐吧', 'info')
    return
  }
  if (audio.value.paused) void audio.value.play().catch(() => ui.notify('音频暂不可播放', 'error'))
  else audio.value.pause()
}
function seek(event: Event) {
  if (audio.value && Number.isFinite(audio.value.duration)) {
    audio.value.currentTime = Number((event.target as HTMLInputElement).value)
    player.time = audio.value.currentTime
  }
}
function ended() {
  if (player.queue.length > 1) player.adjacent(1)
  else player.playing = false
}
function audioError() {
  player.playing = false
  ui.notify('音频暂不可播放，请重新获取音乐详情', 'error')
}
onBeforeUnmount(() => audio.value?.pause())
</script>
<template>
  <footer class="player-bar" aria-label="音乐播放器">
    <audio
      ref="audio"
      :src="player.current?.audioUrl || undefined"
      preload="metadata"
      @timeupdate="player.time = audio?.currentTime || 0"
      @loadedmetadata="player.length = audio?.duration || 0"
      @play="player.playing = true"
      @pause="player.playing = false"
      @ended="ended"
      @error="audioError"
    />
    <div class="now-playing">
      <CoverArt :variant="player.current?.artwork || 'cloud'" />
      <div class="truncate">
        <strong>{{ player.current?.title || '让喜欢的音乐，陪你一会儿' }}</strong><span>{{
          player.current?.artists.map((a) => a.name).join(' / ') || '选一首歌，开始聆听'
        }}</span>
      </div>
      <AppIcon class="player-note" name="AudioLines" />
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
      <div class="progress-row">
        <span>{{ duration(player.time) }}</span><input
          type="range"
          aria-label="播放进度"
          min="0"
          :max="player.length || 1"
          :value="player.time"
          step="0.1"
          :disabled="!player.current"
          @input="seek"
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
    <aside v-if="queueOpen" class="queue-panel">
      <div class="section-heading">
        <h3>
          正在播放 <span class="muted">{{ player.queue.length }}</span>
        </h3>
        <button class="icon-button" aria-label="关闭播放队列" @click="queueOpen = false">
          <AppIcon name="X" />
        </button>
      </div>
      <p v-if="!player.queue.length" class="muted">播放一首音乐后，这里会显示队列。</p>
      <button
        v-for="t in player.queue"
        :key="t.id"
        class="queue-item"
        :class="{ active: player.current?.id === t.id }"
        @click="player.play(t, player.queue, player.accessMode)"
      >
        <AppIcon :name="player.current?.id === t.id ? 'AudioLines' : 'Music2'" :size="17" /><span>{{
          t.title
        }}</span
        ><small>{{ duration(t.durationSeconds) }}</small>
      </button>
    </aside>
  </footer>
</template>
