<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import { useResource } from '../composables/useResource'
import { usePlayerStore } from '../stores/player'
import { statusNames } from '../lib/format'
import AppIcon from '../components/AppIcon.vue'
import ResourceState from '../components/ResourceState.vue'
const route = useRoute(),
  player = usePlayerStore(),
  resource = useResource(() => api.getAdminOverview()),
  section = computed(() => String(route.params.section)),
  catalogTab = ref<'artists' | 'albums' | 'tags'>('artists')
const pending = computed(
  () => resource.data.value?.tracks.filter((t) => t.status === 'pending') || [],
)
const counts = computed(() => {
  const tracks = resource.data.value?.tracks || []
  return Object.keys(statusNames).map((status) => ({
    status,
    label: statusNames[status as keyof typeof statusNames],
    count: tracks.filter((t) => t.status === status).length,
  }))
})
</script>
<template>
  <section class="page-intro">
    <div>
      <p class="eyebrow">SHIYIN WORKSPACE</p>
      <h1>管理后台</h1>
      <p class="muted">维护好内容，让每一种声音都被认真对待。</p>
    </div>
    <span class="demo-badge">功能预留</span>
  </section>
  <nav class="tabs" aria-label="管理后台分类">
    <RouterLink to="/admin/reviews" :class="{ active: section === 'reviews' }"
      ><AppIcon name="ShieldCheck" :size="17" />音乐审核</RouterLink
    ><RouterLink to="/admin/catalog" :class="{ active: section === 'catalog' }"
      ><AppIcon name="FolderMusic" :size="17" />基础资料</RouterLink
    ><RouterLink to="/admin/stats" :class="{ active: section === 'stats' }"
      ><AppIcon name="ChartNoAxesCombined" :size="17" />数据统计</RouterLink
    >
  </nav>
  <p class="notice">
    本轮预留管理端布局、列表与试听入口。审核、下架和资料维护操作将在后续开发中接入。
  </p>
  <ResourceState
    :loading="resource.loading.value"
    :error="resource.error.value"
    @retry="resource.load"
    ><section v-if="section === 'reviews'" class="panel">
      <div class="section-heading">
        <h2>待审核音乐</h2>
        <span class="muted">{{ pending.length }} 项待处理</span>
      </div>
      <ResourceState :empty="!pending.length" message="当前没有待审音乐"
        ><div class="admin-table-wrap">
          <table class="admin-table">
            <thead>
              <tr>
                <th>曲名</th>
                <th>上传者</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in pending" :key="t.id">
                <td>{{ t.title }}</td>
                <td>{{ t.uploader.name }}</td>
                <td><span class="status status-pending">待审核</span></td>
                <td>
                  <button class="text-button" @click="player.play(t, pending, 'admin')">
                    <AppIcon name="Play" :size="15" />试听</button
                  ><span class="muted admin-placeholder">审核操作待接入</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div></ResourceState
      >
    </section>
    <section v-else-if="section === 'catalog'" class="panel">
      <div class="section-heading">
        <h2>基础资料</h2>
        <span class="muted">只读预览</span>
      </div>
      <div class="tag-filters">
        <button
          v-for="(label, key) in { artists: '歌手', albums: '专辑', tags: '标签' }"
          :key="key"
          :class="{ active: catalogTab === key }"
          @click="catalogTab = key"
        >
          {{ label }}
        </button>
      </div>
      <div class="admin-table-wrap">
        <table class="admin-table">
          <thead>
            <tr>
              <th>编号</th>
              <th>名称</th>
              <th>说明</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in resource.data.value?.catalog[catalogTab]" :key="item.id">
              <td>{{ item.id }}</td>
              <td>{{ item.name }}</td>
              <td class="muted">资料维护功能已预留</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <section v-else>
      <div class="stat-grid">
        <div class="stat-card">
          <AppIcon name="Music2" /><span>音乐总数</span
          ><strong>{{ resource.data.value?.tracks.length || 0 }}</strong>
        </div>
        <div class="stat-card">
          <AppIcon name="Users" /><span>现存用户</span
          ><strong>{{ resource.data.value?.users.length || 0 }}</strong>
        </div>
        <div class="stat-card">
          <AppIcon name="ListMusic" /><span>音乐标签</span
          ><strong>{{ resource.data.value?.catalog.tags.length || 0 }}</strong>
        </div>
      </div>
      <section class="panel">
        <h2>音乐审核状态</h2>
        <div v-for="c in counts" :key="c.status" class="stat-bar-row">
          <span>{{ c.label }}</span>
          <div>
            <span
              :style="{
                width: `${resource.data.value?.tracks.length ? (c.count / resource.data.value.tracks.length) * 100 : 0}%`,
              }"
            />
          </div>
          <strong>{{ c.count }}</strong>
        </div>
        <p class="subtle-note">此处为当前数据概览；完整标签、用户和注销用户统计页面已预留。</p>
      </section>
    </section></ResourceState
  >
</template>
