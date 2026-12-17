<script setup lang="ts">
import { api } from '../api'
import { useResource } from '../composables/useResource'
import PlaylistCard from '../components/PlaylistCard.vue'
import ResourceState from '../components/ResourceState.vue'
import AppIcon from '../components/AppIcon.vue'
const lists = useResource(() => api.getPlaylists())
</script>
<template>
  <section class="page-intro">
    <div>
      <p class="eyebrow">PUBLIC PLAYLISTS</p>
      <h1>精选歌单</h1>
      <p class="muted">浏览用户公开分享的热门歌单</p>
    </div>
    <AppIcon class="intro-art" name="Disc3" :size="50" />
  </section>
  <div class="section-heading">
    <h2>热门公开歌单</h2>
    <span class="muted">按收藏数排序 · 最多 10 张</span>
  </div>
  <ResourceState
    :loading="lists.loading.value"
    :error="lists.error.value"
    :empty="!lists.data.value?.length"
    message="暂无公开歌单"
    @retry="lists.load"
    ><div class="playlist-grid">
      <PlaylistCard v-for="p in lists.data.value" :key="p.id" :playlist="p" /></div
  ></ResourceState>
</template>
