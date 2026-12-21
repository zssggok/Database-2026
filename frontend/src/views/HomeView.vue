<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import { useResource } from '../composables/useResource'
import type { TrackQuery } from '../types'
import AppIcon from '../components/AppIcon.vue'
import TrackList from '../components/TrackList.vue'
import PlaylistCard from '../components/PlaylistCard.vue'
import ResourceState from '../components/ResourceState.vue'
defineOptions({ name: 'HomeView' })

const route = useRoute(),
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
const keyword = computed<string>((previous) =>
  route.path === '/' ? String(route.query.q || '') : previous ?? '',
)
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
      <h2>热门公开歌单</h2>
      <RouterLink to="/playlists" class="text-button">全部歌单<AppIcon name="ChevronRight" :size="15" /></RouterLink>
    </div>
    <div v-if="lists.data.value?.length" class="discover-cards">
      <PlaylistCard v-for="list in lists.data.value" :key="list.id" :playlist="list" />
    </div>
    <div v-else-if="lists.loading.value" class="discover-cards" role="status" aria-label="正在加载歌单">
      <div v-for="card in 4" :key="card" class="placeholder-card" aria-hidden="true">
        <div class="placeholder-cover" />
        <div class="placeholder-line" />
        <div class="placeholder-line short" />
      </div>
    </div>
    <ResourceState v-else :error="lists.error.value" empty message="暂无公开歌单" @retry="lists.load" />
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
      <div v-if="tracks.loading.value" class="library-placeholder" role="status" aria-label="正在加载曲目">
        <div v-for="row in 6" :key="row" class="placeholder-track" aria-hidden="true">
          <span /><span />
        </div>
      </div>
      <ResourceState
        v-else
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
.placeholder-cover { aspect-ratio: 1; border-radius: 14px; background: var(--surface-subtle); }
.placeholder-cover + .placeholder-line { margin-top: 14px; }
.placeholder-card { padding-bottom: 14px; }
.placeholder-line { height: 14px; width: 68%; margin-top: 10px; border-radius: 5px; background: var(--surface-subtle); }
.placeholder-line.short { height: 10px; width: 42%; margin-top: 6px; }
.discover-cards :deep(.playlist-card) {
  min-width: 0;
  padding: 0;
  border: 0;
  background: transparent;
  box-shadow: none;
}
.discover-cards :deep(.playlist-copy) { padding: 10px 0 0; min-height: 58px; }
.discover-cards :deep(.playlist-copy p) { display: none; }
.discover-cards :deep(.playlist-meta) { flex-wrap: nowrap; gap: 4px 9px; margin-top: 6px; white-space: nowrap; }
.discover-cards :deep(.favorite-button) { top: 8px; right: 8px; bottom: auto; background: var(--surface); }
.discover-cards :deep(.playlist-cover) {
  width: 100%;
  height: auto;
  aspect-ratio: 1;
  border-radius: 14px;
  overflow: hidden;
  background: var(--surface-subtle);
}
.discover-cards :deep(.playlist-cover .cover-art) { display: block; width: 100%; height: 100%; }
.discover-library { padding-top: 18px; border-top: 1px solid var(--border); }
.discover-library :deep(.track-row) { min-height: 58px; padding-block: 6px; }
.library-placeholder { padding-top: 32px; }
.placeholder-track { display: flex; align-items: center; gap: 12px; height: 60px; padding-inline-start: 42px; }
.placeholder-track span { display: block; background: var(--surface-subtle); border-radius: 7px; }
.placeholder-track span:first-child { width: 42px; height: 42px; }
.placeholder-track span:last-child { width: min(33%, 180px); height: 14px; }
@media (max-width: 680px) {
  .discover-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .discover-cards :deep(.playlist-meta > span:first-child) { display: none; }
}
</style>
