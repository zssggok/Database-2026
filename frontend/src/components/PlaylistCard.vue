<script setup lang="ts">
import { ref } from 'vue'
import type { PlaylistView } from '../types'
import AppIcon from './AppIcon.vue'
import CoverArt from './CoverArt.vue'
import { api } from '../api'
import { useActions } from '../composables/useActions'
const props = defineProps<{ playlist: PlaylistView; compact?: boolean }>()
const busy = ref(false)
const { requireAuth, perform } = useActions()
async function favorite() {
  if (!requireAuth() || busy.value) return
  busy.value = true
  await perform(
    () =>
      props.playlist.isFavorite
        ? api.cancelFavorite(props.playlist.id)
        : api.favoritePlaylist(props.playlist.id),
    props.playlist.isFavorite ? '已取消收藏' : '已收藏',
  )
  busy.value = false
}
</script>
<template>
  <article class="playlist-card" :class="{ compact }">
    <RouterLink :to="`/playlists/${playlist.id}`" class="playlist-cover"
      ><CoverArt :variant="playlist.artwork" :seed="`playlist:${playlist.id}`" :src="playlist.coverUrl" /><span class="cover-play"
        ><AppIcon name="ChevronRight" :size="22" /></span
    ></RouterLink>
    <div class="playlist-copy">
      <RouterLink :to="`/playlists/${playlist.id}`" class="playlist-title">{{
        playlist.name
      }}</RouterLink>
      <p>{{ playlist.description || '暂无简介' }}</p>
      <div class="playlist-meta">
        <span
          ><AppIcon :name="playlist.isPublic ? 'Globe2' : 'LockKeyhole'" :size="13" />{{
            playlist.isPublic ? '公开歌单' : '私有歌单'
          }}</span
        ><span v-if="playlist.favoriteCount !== null">{{ playlist.favoriteCount }} 人收藏</span
        ><span v-else>{{ playlist.creator.name }}</span>
        <span v-if="playlist.visibleTrackCount !== null">{{ playlist.visibleTrackCount }} 首</span>
      </div>
    </div>
    <button
      v-if="playlist.isPublic || playlist.isFavorite"
      class="icon-button favorite-button"
      :class="{ favorited: playlist.isFavorite }"
      :aria-label="`${playlist.isFavorite ? '取消收藏' : '收藏'} ${playlist.name}`"
      :disabled="busy"
      @click="favorite"
    >
      <AppIcon name="Heart" :size="19" />
    </button>
  </article>
</template>
