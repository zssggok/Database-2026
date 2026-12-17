<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import { useResource } from '../composables/useResource'
import { usePlayerStore } from '../stores/player'
import { ambientStyle } from '../lib/format'
import CoverArt from '../components/CoverArt.vue'
import TrackList from '../components/TrackList.vue'
import ResourceState from '../components/ResourceState.vue'

const route = useRoute()
const player = usePlayerStore()
const id = computed(() => Number(route.params.id))
const isAlbum = computed(() => route.path.startsWith('/albums/'))
const page = ref(1)
const pageSize = 20
watch(
  [id, isAlbum],
  () => {
    page.value = 1
  },
  { flush: 'sync' },
)
const detail = useResource(
  async () => (isAlbum.value ? api.getAlbum(id.value) : api.getArtist(id.value)),
  [id, isAlbum],
)
const albumCover = useResource(async () => {
  if (!isAlbum.value) return undefined
  const { items } = await api.getTracks({ albumId: id.value, pageSize: 1 })
  return items[0]?.coverUrl
}, [id, isAlbum])
const tracks = useResource(
  () =>
    api.getTracks({
      ...(isAlbum.value ? { albumId: id.value } : { artistId: id.value }),
      page: page.value,
      pageSize,
    }),
  [id, isAlbum, page],
)
const artwork = computed(
  () => tracks.data.value?.items[0]?.artwork ?? (isAlbum.value ? 'ocean' : 'mountain'),
)
const coverSeed = computed(() => `${isAlbum.value ? 'album' : 'artist'}:${id.value}`)
const releaseDate = computed(() => {
  const item = detail.data.value
  return item && 'releaseDate' in item ? item.releaseDate : null
})
function playTracks() {
  const items = tracks.data.value?.items ?? []
  if (items[0]) void player.play(items[0], items)
}
</script>

<template>
  <RouterLink to="/" class="back-link">返回发现音乐</RouterLink>
  <ResourceState :loading="detail.loading.value" :error="detail.error.value" @retry="detail.load">
    <section
      v-if="detail.data.value"
      class="detail-hero ambient-hero collection-hero"
      :style="ambientStyle(artwork, coverSeed)"
    >
      <CoverArt class="detail-cover" :variant="artwork" :seed="coverSeed" :src="albumCover.data.value ?? undefined" />
      <div class="detail-copy">
        <p class="eyebrow">{{ isAlbum ? '专辑' : '歌手' }}</p>
        <h1>{{ detail.data.value.name }}</h1>
        <p v-if="detail.data.value.bio" class="detail-description">{{ detail.data.value.bio }}</p>
        <div class="detail-meta">
          <span v-if="releaseDate">发行于 {{ releaseDate }}</span>
          <span v-if="tracks.data.value">{{ tracks.data.value.total }} 首公开曲目</span>
        </div>
        <button
          class="button primary"
          :disabled="!tracks.data.value?.items.length"
          @click="playTracks"
        >
          播放本页
        </button>
      </div>
    </section>
    <section v-if="detail.data.value" class="panel playlist-contents">
      <h2>公开曲目</h2>
      <ResourceState
        :loading="tracks.loading.value"
        :error="tracks.error.value"
        :empty="!tracks.data.value?.items.length"
        message="暂无公开曲目"
        @retry="tracks.load"
      >
        <TrackList :items="tracks.data.value?.items ?? []" />
      </ResourceState>
      <div
        v-if="(tracks.data.value?.total ?? 0) > pageSize"
        class="button-row collection-pagination"
      >
        <button
          class="button secondary"
          :disabled="page <= 1 || tracks.loading.value"
          @click="page--"
        >
          上一页
        </button>
        <span>第 {{ page }} 页</span>
        <button
          class="button secondary"
          :disabled="page * pageSize >= (tracks.data.value?.total ?? 0) || tracks.loading.value"
          @click="page++"
        >
          下一页
        </button>
      </div>
    </section>
  </ResourceState>
</template>
