<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, isMock } from '../api'
import { useResource } from '../composables/useResource'
import { usePlayerStore } from '../stores/player'
import HeroArt from '../components/HeroArt.vue'
import AppIcon from '../components/AppIcon.vue'
import TrackList from '../components/TrackList.vue'
import PlaylistCard from '../components/PlaylistCard.vue'
import ResourceState from '../components/ResourceState.vue'
const route = useRoute(),
  player = usePlayerStore(),
  tag = ref<number>(),
  artist = ref(''),
  advanced = ref(false),
  page = ref(1)
const keyword = computed(() => String(route.query.q || ''))
watch([keyword, tag, artist], () => {
  page.value = 1
})
const tracks = useResource(
  () =>
    api.getTracks({
      title: keyword.value,
      artist: artist.value,
      tagId: tag.value,
      page: page.value,
      pageSize: 6,
    }),
  [keyword, artist, tag, page],
)
const catalog = useResource(() => api.getCatalog()),
  lists = useResource(() => api.getPlaylists())
function listen() {
  const items = tracks.data.value?.items
  if (items?.length) void player.play(items[0]!, items)
}
function clearFilters() {
  artist.value = ''
  tag.value = undefined
}
</script>
<template>
  <section class="page-intro">
    <div>
      <p class="eyebrow">YOUR DAILY SOUNDTRACK</p>
      <h1>{{ keyword ? '听见你想找的声音' : '发现你的下一首喜欢' }}</h1>
      <p class="muted">在熟悉的日常里，遇见一点新的旋律。</p>
    </div>
    <span class="intro-note"><AppIcon name="Headphones" :size="17" />好音乐，刚刚好</span>
  </section>
  <section v-if="!keyword" class="discovery-hero">
    <div class="hero-copy">
      <span class="hero-label">拾音 · 此刻推荐</span>
      <h2>给日常，<br />留一点旋律。</h2>
      <p>放慢一点，听听生活里<br class="mobile-break" />那些温柔的回响。</p>
      <button class="button primary" :disabled="!tracks.data.value?.items.length" @click="listen">
        <AppIcon name="Play" :size="16" />开始聆听</button
      ><span v-if="isMock" class="hero-footnote">原创演示音频 · 安心试听</span>
    </div>
    <HeroArt />
  </section>
  <section class="home-columns">
    <div class="music-section">
      <div class="section-heading">
        <div>
          <h2>{{ keyword ? `“${keyword}” 的搜索结果` : '新鲜上架' }}</h2>
          <p class="section-caption">
            {{ keyword ? '按曲名、歌手与标签找到同频的声音' : '一些新的声音，等你按下播放' }}
          </p>
        </div>
        <button class="text-button" :class="{ selected: advanced }" @click="advanced = !advanced">
          <AppIcon name="Settings2" :size="16" />筛选
        </button>
      </div>
      <div class="tag-filters" aria-label="音乐标签筛选">
        <button :class="{ active: !tag }" @click="tag = undefined">全部</button
        ><button
          v-for="g in catalog.data.value?.tags"
          :key="g.id"
          :class="{ active: tag === g.id }"
          @click="tag = g.id"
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
        ><button type="button" class="text-button" @click="clearFilters">清空筛选</button
        ><small>条件同时生效，% 和 _ 可作通配符。</small>
      </form>
      <ResourceState
        :loading="tracks.loading.value"
        :error="tracks.error.value"
        :empty="!tracks.data.value?.items.length"
        message="还没找到这段旋律"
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
    <aside class="home-aside">
      <div class="section-heading">
        <h2>此刻心情</h2>
        <span class="mini-label">MOOD</span>
      </div>
      <div class="mood-card">
        <span class="mood-icon"><AppIcon name="AudioLines" :size="26" /></span>
        <h3>允许自己<br />慢一点。</h3>
        <p>世界很快，<br />你的节奏可以不同。</p>
        <span class="mood-line" />
      </div>
      <div class="sound-note">
        <AppIcon name="Disc3" />
        <div>
          <strong>每一次喜欢，都有回响</strong>
          <p>把音乐加入歌单，<br />收好属于你的心情。</p>
        </div>
      </div>
    </aside>
  </section>
  <section class="featured-section">
    <div class="section-heading">
      <div>
        <h2>总有一张歌单，懂你</h2>
        <p class="section-caption">来自收藏的选择，也许刚好合你心意</p>
      </div>
      <RouterLink to="/playlists" class="text-button">全部歌单</RouterLink>
    </div>
    <ResourceState
      :loading="lists.loading.value"
      :error="lists.error.value"
      :empty="!lists.data.value?.length"
      @retry="lists.load"
      ><div class="playlist-grid">
        <PlaylistCard v-for="p in lists.data.value?.slice(0, 3)" :key="p.id" :playlist="p" /></div
    ></ResourceState>
  </section>
</template>
