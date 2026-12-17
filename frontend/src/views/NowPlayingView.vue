<script setup lang="ts">
import { computed, ref } from 'vue'
import { usePlayerStore } from '../stores/player'
import { ambientStyle, duration, trackCover } from '../lib/format'
import CoverArt from '../components/CoverArt.vue'
import AppIcon from '../components/AppIcon.vue'

const player = usePlayerStore()
const queueOpen = ref(false)
const coverKey = computed(() => trackCover(player.current))
</script>

<template>
  <section class="playback-stage" :style="ambientStyle(player.current?.artwork, coverKey)">
    <div class="stage-main">
      <h1 v-if="!player.current">正在播放</h1>
      <p v-else class="stage-label">正在播放</p>
      <CoverArt
        v-if="player.current"
        class="stage-cover"
        :variant="player.current.artwork"
        :seed="coverKey"
        :src="player.current.coverUrl"
      />
      <template v-if="player.current">
        <h1>{{ player.current.title }}</h1>
        <p class="stage-artist">{{ player.current.artists.map(({ name }) => name).join(' / ') || '未填写歌手' }}</p>
        <div class="stage-progress">
          <span>{{ duration(player.time) }}</span>
          <input
            type="range"
            aria-label="当前曲目进度"
            min="0"
            :max="player.length || 1"
            :value="player.time"
            step="0.1"
            :style="{ '--fill': `${player.length ? Math.min(100, player.time / player.length * 100) : 0}%` }"
            @input="player.seekTo(Number(($event.target as HTMLInputElement).value))"
          />
          <span>{{ duration(player.length) }}</span>
        </div>
        <div class="stage-controls">
          <button :disabled="player.loading" aria-label="上一首曲目" @click="player.adjacent(-1)">
            <AppIcon name="SkipBack" />
          </button>
          <button class="stage-play" :disabled="player.loading" :aria-label="player.playing ? '暂停当前曲目' : '播放当前曲目'" @click="player.togglePlayback()">
            <AppIcon :name="player.playing ? 'Pause' : 'Play'" :size="24" />
          </button>
          <button :disabled="player.loading" aria-label="下一首曲目" @click="player.adjacent(1)">
            <AppIcon name="SkipForward" />
          </button>
        </div>
        <RouterLink v-if="player.accessMode === 'public'" class="stage-link" :to="`/tracks/${player.current.id}`">
          查看曲目和评论<AppIcon name="ChevronRight" :size="16" />
        </RouterLink>
      </template>
      <template v-else>
        <p class="stage-artist">当前没有播放的音乐</p>
        <RouterLink class="stage-link" to="/">发现音乐<AppIcon name="ChevronRight" :size="16" /></RouterLink>
      </template>
    </div>
    <div class="stage-queue" :class="{ 'queue-expanded': queueOpen }">
      <button class="stage-queue-toggle" type="button" :aria-expanded="queueOpen" @click="queueOpen = !queueOpen">
        <span>播放队列 · {{ player.queue.length }} 首</span>
        <AppIcon :name="queueOpen ? 'ChevronUp' : 'ChevronDown'" :size="18" />
      </button>
      <section class="stage-queue-body">
        <h2>播放队列 <small>{{ player.queue.length }} 首</small></h2>
        <p v-if="!player.queue.length" class="stage-artist">播放队列为空</p>
        <button
          v-for="track in player.queue"
          :key="track.id"
          class="stage-track"
          :aria-current="player.current?.id === track.id ? 'true' : undefined"
          :disabled="player.loading"
          @click="player.playQueued(track)"
        >
          <CoverArt :variant="track.artwork" :seed="trackCover(track)" :src="track.coverUrl" />
          <span class="stage-track-name"><strong>{{ track.title }}</strong><small>{{ track.artists.map(({ name }) => name).join(' / ') || '未填写歌手' }}</small></span>
          <AppIcon v-if="player.current?.id === track.id" name="AudioLines" :size="16" />
          <small v-else>{{ duration(track.durationSeconds) }}</small>
        </button>
      </section>
    </div>
  </section>
</template>

<style scoped>
.playback-stage {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
  gap: clamp(24px, 5vw, 65px);
  border-radius: 22px;
  padding: clamp(24px, 5vw, 60px);
  background:
    radial-gradient(ellipse at 10% 5%, color-mix(in srgb, var(--ambient-a) 31%, transparent), transparent 60%),
    radial-gradient(ellipse at 100% 100%, color-mix(in srgb, var(--ambient-b) 22%, transparent), transparent 62%),
    #0b101a;
  color: #f7f8fb;
  box-shadow: 0 24px 48px rgb(12 18 30 / 16%);
}
.stage-main { min-width: 0; max-width: 460px; }
.stage-label, .stage-artist, .stage-progress, .stage-queue small { color: #c2ccde; }
.stage-label { font-size: 13px; margin-bottom: 14px; }
.stage-cover {
  display: block;
  width: min(100%, 325px);
  height: auto;
  aspect-ratio: 1;
  border-radius: 15px;
  margin-bottom: 20px;
  box-shadow: 0 18px 34px rgb(0 0 0 / 32%);
}
.stage-main h1 {
  margin: 0 0 6px;
  color: inherit;
  font-size: var(--title-size);
  line-height: 1.25;
  overflow-wrap: anywhere;
}
.stage-artist { margin: 0 0 16px; overflow-wrap: anywhere; }
.stage-progress {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.stage-progress input {
  width: 100%;
  min-width: 0;
  height: 5px;
  padding: 0;
  border: 0;
  accent-color: #eef4ff;
  background: linear-gradient(to right, #eef4ff var(--fill), #526177 var(--fill));
}
.stage-controls { display: flex; align-items: center; justify-content: center; gap: 16px; margin: 14px 0 16px; }
.stage-controls button {
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border: 0;
  border-radius: 50%;
  background: #ffffff12;
  color: #f7f8fb;
}
.stage-controls .stage-play { width: 55px; height: 55px; background: #f3f6fd; color: #0b101a; }
.stage-link { display: inline-flex; align-items: center; gap: 4px; color: #f7f8fb; font-size: 14px; }
.stage-link:hover { text-decoration: underline; }
.stage-queue { min-width: 0; align-self: start; border: 1px solid #ffffff28; border-radius: 16px; background: #0b101a80; }
.stage-queue-body { max-height: 540px; overflow-y: auto; padding: 18px; }
.stage-queue h2 { color: inherit; margin: 0 0 12px; font-size: 18px; }
.stage-queue h2 small { margin-left: 4px; font-size: 12px; font-weight: 400; }
.stage-queue-toggle { display: none; }
.stage-track {
  width: 100%;
  display: grid;
  grid-template-columns: 37px minmax(0, 1fr) auto;
  gap: 10px;
  align-items: center;
  padding: 7px;
  border: 0;
  border-radius: 9px;
  text-align: left;
  background: transparent;
  color: inherit;
}
.stage-track:hover, .stage-track[aria-current='true'] { background: #ffffff16; }
.stage-track .cover-art { width: 37px; height: 37px; border-radius: 5px; }
.stage-track-name > * { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.stage-track-name small { margin-top: 2px; font-size: var(--music-meta-size); }
@media (max-width: 700px) {
  .playback-stage { grid-template-columns: minmax(0, 1fr); padding: 22px 18px; gap: 20px; }
  .stage-main { width: 100%; max-width: 420px; margin: 0 auto; }
  .stage-cover { width: min(100%, 250px, 55vw); margin: 0 auto 16px; }
  .stage-queue-toggle {
    display: flex;
    width: 100%;
    justify-content: space-between;
    align-items: center;
    padding: 11px 13px;
    border: 0;
    border-radius: 12px;
    background: transparent;
    color: inherit;
  }
  .stage-queue-body { display: none; max-height: 300px; padding: 0 10px 10px; }
  .queue-expanded .stage-queue-body { display: block; }
  .stage-queue h2 { display: none; }
}
</style>
