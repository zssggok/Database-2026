<script setup lang="ts">
import { vServerErrors } from '../composables/serverErrors'
const serverError = ref<unknown>(null)
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import { useResource } from '../composables/useResource'
import { useAuthStore } from '../stores/auth'
import { useUiStore } from '../stores/ui'
import { errorMessage, statusNames } from '../lib/format'
import TrackList from '../components/TrackList.vue'
import PlaylistCard from '../components/PlaylistCard.vue'
import ResourceState from '../components/ResourceState.vue'
import AppIcon from '../components/AppIcon.vue'
import type { TrackStatus } from '../types'
const route = useRoute(),
  router = useRouter(),
  auth = useAuthStore(),
  ui = useUiStore(),
  status = ref<TrackStatus | ''>('')
const tabs = [
  { id: 'tracks', name: '我的上传' },
  { id: 'playlists', name: '我的歌单' },
  { id: 'favorites', name: '我的收藏' },
  { id: 'profile', name: '个人资料' },
]
const tab = computed(() =>
  tabs.some((t) => t.id === route.query.tab) ? String(route.query.tab) : 'tracks',
)
const resource = useResource(async () => {
  const [tracks, playlists, favorites] = await Promise.all([
    api.getMyTracks(),
    api.getMyPlaylists(),
    api.getFavorites(),
  ])
  return { tracks, playlists, favorites }
})
const filtered = computed(
  () => resource.data.value?.tracks.filter((t) => !status.value || t.status === status.value) || [],
)
const nickname = ref(''),
  bio = ref(''),
  busy = ref(false),
  error = ref(''),
  password = ref(''),
  deleteError = ref('')
watch(
  () => auth.user,
  (u) => {
    nickname.value = u?.nickname || ''
    bio.value = u?.bio || ''
  },
  { immediate: true },
)
async function save() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  serverError.value = null
  try {
    auth.user = await api.updateProfile(nickname.value, bio.value)
    ui.notify('个人资料已更新')
  } catch (e) {
    serverError.value = e
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function deleteAccount() {
  if (busy.value || !password.value) return
  if (
    !(await ui.confirm(
      '永久注销账号？',
      '你的音乐与评论将保留并显示为已注销用户，歌单与收藏将删除，无法恢复。',
    ))
  )
    return
  busy.value = true
  deleteError.value = ''
  serverError.value = null
  try {
    await api.deleteAccount(password.value)
    password.value = ''
    auth.user = null
    ui.changed()
    ui.notify('账号已注销')
    await router.replace('/')
  } catch (e) {
    serverError.value = e
    deleteError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <section class="profile-heading">
    <span class="profile-avatar">{{
      (auth.user?.nickname || auth.user?.username || '音').slice(0, 1)
    }}</span>
    <div>
      <p class="eyebrow">MY MUSIC SPACE</p>
      <h1>{{ auth.user?.nickname || auth.user?.username }}</h1>
      <p class="muted">{{ auth.user?.bio || '在这里，慢慢收藏你的音乐日常。' }}</p>
    </div>
    <RouterLink to="/upload" class="button primary"
      ><AppIcon name="Upload" :size="17" />上传音乐</RouterLink
    >
  </section>
  <nav class="tabs" aria-label="个人中心分类">
    <RouterLink
      v-for="t in tabs"
      :key="t.id"
      :to="{ path: '/me', query: { tab: t.id } }"
      :class="{ active: tab === t.id }"
      >{{ t.name }}</RouterLink
    >
  </nav>
  <section v-if="tab === 'profile'" class="panel profile-form">
    <h2>让大家认识你</h2>
    <p class="muted">简单介绍一下此刻的你。</p>
    <form v-server-errors="serverError" @submit.prevent="save">
      <label class="field">用户名<input :value="auth.user?.username" disabled /></label
      ><label class="field">邮箱<input :value="auth.user?.email" disabled /></label
      ><label class="field"
        >昵称<input
          v-model="nickname"
          name="nickname"
          maxlength="50"
          placeholder="希望大家怎么称呼你" /></label
      ><label class="field"
        >个人简介<textarea
          v-model="bio"
          name="bio"
          rows="4"
          maxlength="2000"
          placeholder="和音乐有关的小故事…"
        />
      </label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <button class="button primary" :disabled="busy">{{ busy ? '保存中…' : '保存资料' }}</button>
    </form>
    <hr />
    <h2>注销账号</h2>
    <p class="muted">音乐与评论会保留，歌单与收藏会删除，此操作无法恢复。</p>
    <form v-server-errors="serverError" @submit.prevent="deleteAccount">
      <label class="field"
        >当前密码<input
          v-model="password"
          name="current_password"
          type="password"
          autocomplete="current-password"
          required
          maxlength="128"
      /></label>
      <p v-if="deleteError" class="form-error" role="alert">{{ deleteError }}</p>
      <button class="button danger" :disabled="busy || !password">永久注销账号</button>
    </form>
  </section>
  <ResourceState
    v-else
    :loading="resource.loading.value"
    :error="resource.error.value"
    @retry="resource.load"
    ><section v-if="tab === 'tracks'" class="panel">
      <div class="section-heading">
        <h2>我分享的声音</h2>
        <select v-model="status" aria-label="按审核状态筛选" class="compact-select">
          <option value="">全部状态</option>
          <option v-for="(label, key) in statusNames" :key="key" :value="key">{{ label }}</option>
        </select>
      </div>
      <ResourceState :empty="!filtered.length" message="还没有这一状态的音乐"
        ><TrackList :items="filtered" show-status show-edit scope="owned"
      /></ResourceState>
      <p class="subtle-note">音乐资料修改后会重新审核；未公开内容仅自己和管理员可见。</p>
    </section>
    <template v-else
      ><div class="section-heading">
        <h2>{{ tab === 'playlists' ? '把喜欢的声音放在一起' : '收藏过的心动' }}</h2>
        <button
          v-if="tab === 'playlists'"
          class="button secondary"
          @click="ui.createPlaylistOpen = true"
        >
          <AppIcon name="Plus" :size="17" />创建歌单
        </button>
      </div>
      <ResourceState
        :empty="
          !(tab === 'playlists' ? resource.data.value?.playlists : resource.data.value?.favorites)
            ?.length
        "
        :message="tab === 'playlists' ? '还没有自己的歌单' : '收藏夹还空着'"
        ><div class="playlist-grid">
          <PlaylistCard
            v-for="p in tab === 'playlists'
              ? resource.data.value?.playlists
              : resource.data.value?.favorites"
            :key="p.id"
            :playlist="p"
          />
        </div>
        <button
          v-if="tab === 'favorites'"
          class="button secondary"
          @click="router.push('/playlists')"
        >
          去发现歌单
        </button></ResourceState
      ></template
    ></ResourceState
  >
</template>
