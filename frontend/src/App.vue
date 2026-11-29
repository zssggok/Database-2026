<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from './stores/auth'
import { useUiStore } from './stores/ui'
import { useActions } from './composables/useActions'
import { api, isMock } from './api'
import AppIcon from './components/AppIcon.vue'
import GlobalPlayer from './components/GlobalPlayer.vue'
import GlobalDialogs from './components/GlobalDialogs.vue'
const auth = useAuthStore(),
  ui = useUiStore(),
  route = useRoute(),
  router = useRouter(),
  { requireAuth, perform } = useActions(),
  search = ref('')
watch(
  () => route.fullPath,
  () => {
    ui.mobileMenu = false
    search.value = String(route.query.q || '')
  },
  { immediate: true },
)
function find() {
  void router.push({ path: '/', query: search.value.trim() ? { q: search.value.trim() } : {} })
}
function create() {
  if (requireAuth()) ui.createPlaylistOpen = true
}
async function logout() {
  if (await perform(() => auth.logout(), '已退出登录')) await router.push('/')
}
async function reset() {
  if (await ui.confirm('重置演示数据', '这会恢复内置演示数据、清除本地新建内容并退出演示账号。')) {
    if (await perform(() => api.resetDemo(), '演示数据已恢复')) {
      window.location.assign('/')
    }
  }
}
</script>
<template>
  <div class="app-shell">
    <button
      v-if="ui.mobileMenu"
      class="sidebar-backdrop"
      aria-label="关闭导航"
      @click="ui.mobileMenu = false"
    />
    <aside class="sidebar" :class="{ open: ui.mobileMenu }">
      <RouterLink to="/" class="brand" aria-label="拾音首页"
        ><span class="brand-mark"><AppIcon name="AudioLines" :size="27" /></span
        ><span>拾音<small>SHIYIN MUSIC</small></span></RouterLink
      >
      <p class="nav-label">探索音乐</p>
      <nav class="nav-group" aria-label="探索音乐">
        <RouterLink to="/" :class="{ active: route.path === '/' }"
          ><AppIcon name="Compass" />发现音乐</RouterLink
        ><RouterLink to="/playlists" :class="{ active: route.path === '/playlists' }"
          ><AppIcon name="Disc3" />精选歌单</RouterLink
        >
      </nav>
      <p class="nav-label personal-label">我的音乐</p>
      <nav class="nav-group" aria-label="我的音乐">
        <RouterLink
          to="/me?tab=tracks"
          :class="{ active: route.path === '/me' && route.query.tab === 'tracks' }"
          ><AppIcon name="Music2" />我的上传</RouterLink
        ><RouterLink
          to="/me?tab=playlists"
          :class="{ active: route.path === '/me' && route.query.tab === 'playlists' }"
          ><AppIcon name="ListMusic" />我的歌单</RouterLink
        ><RouterLink
          to="/me?tab=favorites"
          :class="{ active: route.path === '/me' && route.query.tab === 'favorites' }"
          ><AppIcon name="Heart" />我的收藏</RouterLink
        >
      </nav>
      <button class="create-playlist-button" @click="create">
        <AppIcon name="Plus" :size="17" />创建歌单
      </button>
      <nav v-if="auth.user?.role === 'admin'" class="nav-group admin-nav">
        <RouterLink to="/admin/reviews" :class="{ active: route.path.startsWith('/admin') }"
          ><AppIcon name="ShieldCheck" />管理后台<span class="small-badge">预留</span></RouterLink
        >
      </nav>
      <div class="sidebar-bottom">
        <div class="listening-note">
          <AppIcon name="Headphones" :size="22" />
          <p>生活有隙<br /><strong>音乐来填。</strong></p>
        </div>
        <button v-if="isMock" class="reset-demo" @click="reset">
          <AppIcon name="RotateCcw" :size="14" />重置演示数据</button
        ><small>拾起声音，收藏日常。</small>
      </div>
    </aside>
    <div class="app-main">
      <header class="topbar">
        <button
          class="icon-button mobile-menu"
          aria-label="打开导航"
          :aria-expanded="ui.mobileMenu"
          @click="ui.mobileMenu = !ui.mobileMenu"
        >
          <AppIcon name="Menu" />
        </button>
        <form class="global-search" role="search" @submit.prevent="find">
          <AppIcon name="Search" :size="18" /><input
            v-model="search"
            aria-label="搜索音乐"
            placeholder="搜索你想听的音乐…"
            maxlength="100"
          /><kbd>Enter</kbd>
        </form>
        <div class="topbar-actions">
          <span v-if="isMock" class="demo-badge">演示模式</span
          ><RouterLink to="/upload" class="upload-link"
            ><AppIcon name="Upload" :size="17" /><span>上传音乐</span></RouterLink
          ><template v-if="auth.user"
            ><RouterLink to="/me?tab=profile" class="account-link"
              ><span class="avatar">{{
                (auth.user.nickname || auth.user.username).slice(0, 1)
              }}</span
              ><span>{{ auth.user.nickname || auth.user.username }}</span></RouterLink
            ><button class="icon-button logout-button" aria-label="退出登录" @click="logout">
              <AppIcon name="LogOut" :size="17" /></button></template
          ><RouterLink v-else to="/login" class="button primary login-link">登录 / 注册</RouterLink>
        </div>
      </header>
      <main id="main-content" class="page-content"><RouterView /></main>
      <div class="page-footer">SHIYIN MUSIC <span>每一种心情，都值得被听见。</span></div>
    </div>
    <GlobalPlayer /><GlobalDialogs />
  </div>
</template>
