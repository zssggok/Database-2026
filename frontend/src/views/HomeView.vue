<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import { useResource } from '../composables/useResource'
import { usePlayerStore } from '../stores/player'
import type { TrackQuery } from '../types'
import CoverArt from '../components/CoverArt.vue'
import { trackCover } from '../lib/format'
import AppIcon from '../components/AppIcon.vue'
import TrackList from '../components/TrackList.vue'
import PlaylistCard from '../components/PlaylistCard.vue'
import ResourceState from '../components/ResourceState.vue'
const route = useRoute(),
  player = usePlayerStore(),
  tags = ref<number[]>([]),
  album = ref<number>(),
  sort = ref<NonNullable<TrackQuery['sort']>>('newest'),
  artist = ref(''),
  debouncedArtist = ref(''),
  advanced = ref(false),
  page = ref(1)
let artistTimer: ReturnType<typeof setTimeout> | undefined
watch(artist, (value) => {
  clearTimeout(artistTimer)
  if (!value.trim()) {
    debouncedArtist.value = ''
    return
  }
  artistTimer = setTimeout(() => {
    debouncedArtist.value = value
  }, 250)
})
onBeforeUnmount(() => clearTimeout(artistTimer))
const keyword = computed(() => String(route.query.q || ''))
watch(
  [keyword, tags, album, sort, debouncedArtist],
  () => {
    page.value = 1
  },
  { flush: 'sync' },
)
const tracks = useResource(
  () =>
    api.getTracks({
      title: keyword.value,
      artist: debouncedArtist.value,
      tagIds: tags.value,
      albumId: album.value,
      sort: sort.value,
      page: page.value,
      pageSize: 6,
    }),
  [keyword, debouncedArtist, tags, album, sort, page],
)
const catalog = useResource(() => api.getCatalog()),
  lists = useResource(() => api.getPlaylists(4))
function clearFilters() {
  artist.value = ''
  debouncedArtist.value = ''
  tags.value = []
  album.value = undefined
  sort.value = 'newest'
}
function toggleTag(id: number) {
  tags.value = tags.value.includes(id) ? tags.value.filter((tag) => tag !== id) : [...tags.value, id]
}
</script>
<template>
  <section class="page-intro discover-intro">
    <div>
      <h1>{{ keyword ? '搜索结果' : '发现音乐' }}</h1>
    </div>
  </section>
  <section v-if="!keyword" class="discover-shelf">
    <div class="section-heading">
      <h2>{{ lists.data.value?.length ? '热门公开歌单' : '挑一首听' }}</h2>
      <RouterLink to="/playlists" class="text-button">全部歌单<AppIcon name="ChevronRight" :size="15" /></RouterLink>
    </div>
    <div v-if="lists.data.value?.length" class="discover-cards" :class="{ 'three-cards': lists.data.value.length === 3 }">
      <PlaylistCard v-for="list in lists.data.value" :key="list.id" :playlist="list" />
    </div>
    <div v-else-if="tracks.data.value?.items.length" class="discover-cards">
      <article v-for="track in tracks.data.value.items.slice(0, 4)" :key="track.id" class="track-tile">
        <button class="track-tile-cover" :aria-label="`试听 ${track.title}`" :disabled="player.loading"
          @click="player.play(track, tracks.data.value!.items)">
          <CoverArt :variant="track.artwork" :seed="trackCover(track)" :src="track.coverUrl" />
          <span class="tile-play"><AppIcon name="Play" :size="20" /></span>
        </button>
        <RouterLink :to="`/tracks/${track.id}`" class="truncate">{{ track.title }}</RouterLink>
        <small class="truncate">{{ track.artists.map(({ name }) => name).join(' / ') || '未填写歌手' }}</small>
      </article>
    </div>
    <ResourceState v-else :loading="lists.loading.value || tracks.loading.value" :error="lists.error.value" empty message="曲库还没有公开音乐" @retry="lists.load">
      <template #empty-action><RouterLink to="/upload" class="button secondary">上传音乐</RouterLink></template>
    </ResourceState>
  </section>
  <section class="discover-library">
    <div class="music-section">
      <div class="section-heading">
        <div>
          <h2>{{ keyword ? `“${keyword}” 的搜索结果` : sort === 'newest' ? '最新上架' : '公开曲库' }}</h2>
        </div>
        <button class="text-button" :class="{ selected: advanced }" @click="advanced = !advanced">
          <AppIcon name="Settings2" :size="16" />筛选
        </button>
      </div>
      <div class="tag-filters" aria-label="音乐标签筛选">
        <button :class="{ active: !tags.length }" :aria-pressed="!tags.length" @click="tags = []">全部</button
        ><button
          v-for="g in catalog.data.value?.tags"
          :key="g.id"
          :class="{ active: tags.includes(g.id) }"
          :aria-pressed="tags.includes(g.id)"
          @click="toggleTag(g.id)"
        >
          {{ g.name }}
        </button>
      </div>
      <form v-if="advanced" class="inline-filter" @submit.prevent>
        <label
          >歌手<input
            v-model="artist"
            aria-label="按歌手筛选"
            maxlength="100"
            placeholder="输入歌手名称" /></label
        >
        <label>专辑<select v-model="album" aria-label="按专辑筛选">
          <option :value="undefined">全部专辑</option>
          <option v-for="item in catalog.data.value?.albums" :key="item.id" :value="item.id">{{ item.name }}</option>
        </select></label>
        <label>排序<select v-model="sort" aria-label="曲库排序">
          <option value="newest">最新发布</option><option value="oldest">最早发布</option>
          <option value="title">曲名</option><option value="duration">时长从短到长</option>
        </select></label>
        <button type="button" class="text-button" @click="clearFilters">重置筛选和排序</button>
        <small>曲目须匹配全部选中的标签。搜索支持 % 和 _ 通配符。</small>
      </form>
      <ResourceState
        :loading="tracks.loading.value"
        :error="tracks.error.value"
        :empty="!tracks.data.value?.items.length"
        message="没有找到匹配的音乐"
        hint="可以调整筛选条件，或清空关键词重新搜索"
        @retry="tracks.load"
        ><TrackList :items="tracks.data.value?.items || []"
      /></ResourceState>
      <div v-if="tracks.data.value?.total" class="pagination">
        <span>共 {{ tracks.data.value.total }} 首音乐</span>
        <div>
          <button
            class="icon-button"
            aria-label="上一页音乐"
            :disabled="page === 1 || tracks.loading.value"
            @click="page--"
          >
            <AppIcon name="ChevronLeft" :size="17" /></button
          ><span>{{ page }} / {{ Math.max(1, Math.ceil(tracks.data.value.total / 6)) }}</span
          ><button
            class="icon-button"
            aria-label="下一页音乐"
            :disabled="page * 6 >= tracks.data.value.total || tracks.loading.value"
            @click="page++"
          >
            <AppIcon name="ChevronRight" :size="17" />
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.discover-intro {
  align-items: center;
  margin-bottom: clamp(20px, 3vw, 32px);
}
.discover-intro h1 {
  font-size: var(--title-size);
  line-height: 1.25;
}
.discover-shelf { margin-bottom: clamp(24px, 4vw, 42px); }
.discover-shelf .section-heading { margin-bottom: 14px; }
.discover-cards {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  align-items: start;
  gap: clamp(12px, 2vw, 24px);
}
.discover-cards.three-cards { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.discover-cards :deep(.playlist-card) {
  min-width: 0;
  padding: 0;
  border: 0;
  background: transparent;
  box-shadow: none;
}
.discover-cards :deep(.playlist-copy) { padding: 10px 0 0; }
.discover-cards :deep(.playlist-copy p) { display: none; }
.discover-cards :deep(.playlist-meta) { flex-wrap: wrap; gap: 4px 9px; margin-top: 6px; }
.discover-cards :deep(.favorite-button) { top: 8px; right: 8px; bottom: auto; background: var(--surface); }
.discover-cards :deep(.playlist-cover),
.track-tile-cover {
  width: 100%;
  height: auto;
  aspect-ratio: 1;
  border-radius: 14px;
  overflow: hidden;
}
.discover-cards :deep(.playlist-cover .cover-art),
.track-tile-cover .cover-art { display: block; width: 100%; height: 100%; }
.track-tile { min-width: 0; display: grid; gap: 5px; }
.track-tile > a { margin-top: 5px; font-size: var(--music-title-size); font-weight: 500; }
.track-tile small { color: var(--muted); font-size: var(--music-meta-size); }
.track-tile-cover { position: relative; display: block; padding: 0; border: 0; }
.tile-play {
  position: absolute;
  bottom: 10px;
  right: 10px;
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  background: #101624;
  color: white;
}
.discover-library { padding-top: 18px; border-top: 1px solid var(--border); }
.discover-library :deep(.track-row) { min-height: 58px; padding-block: 6px; }
@media (max-width: 680px) {
  .discover-cards, .discover-cards.three-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
