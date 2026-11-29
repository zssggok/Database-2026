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
      <p class="eyebrow">MADE FOR YOUR MOMENTS</p>
      <h1>总有声音，与你同频</h1>
      <p class="muted">从大家收藏的歌单里，发现下一段喜欢。</p>
    </div>
    <AppIcon class="intro-art" name="Disc3" :size="50" />
  </section>
  <div class="section-heading">
    <h2>精选公开歌单</h2>
    <span class="muted">按收藏数量排序 · 最多 10 张</span>
  </div>
  <ResourceState
    :loading="lists.loading.value"
    :error="lists.error.value"
    :empty="!lists.data.value?.length"
    @retry="lists.load"
    ><div class="playlist-grid">
      <PlaylistCard v-for="p in lists.data.value" :key="p.id" :playlist="p" /></div
  ></ResourceState>
</template>
