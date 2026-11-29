<script setup lang="ts">
import { vServerErrors } from '../composables/serverErrors'
const serverError = ref<unknown>(null)
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AppDialog from './AppDialog.vue'
import AppIcon from './AppIcon.vue'
import { useUiStore } from '../stores/ui'
import { api } from '../api'
import { errorMessage } from '../lib/format'
import type { PlaylistView } from '../types'
const ui = useUiStore(),
  router = useRouter(),
  name = ref(''),
  description = ref(''),
  error = ref(''),
  busy = ref(false),
  lists = ref<PlaylistView[]>([]),
  selected = ref<number | null>(null),
  loading = ref(false)
function createFirstPlaylist() {
  ui.trackToAdd = null
  ui.createPlaylistOpen = true
}
watch(
  () => ui.createPlaylistOpen,
  (open) => {
    if (open) {
      name.value = ''
      description.value = ''
      error.value = ''
    }
  },
)
watch(
  () => ui.trackToAdd,
  async (id) => {
    if (id === null) return
    error.value = ''
    selected.value = null
    loading.value = true
    try {
      lists.value = await api.getMyPlaylists()
      selected.value = lists.value[0]?.id ?? null
    } catch (e) {
      serverError.value = e
      error.value = errorMessage(e)
    } finally {
      loading.value = false
    }
  },
)
async function create() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const p = await api.createPlaylist(name.value, description.value)
    ui.createPlaylistOpen = false
    ui.changed()
    ui.notify('新歌单创建好了，默认仅自己可见')
    await router.push(`/playlists/${p.id}`)
  } catch (e) {
    serverError.value = e
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function add() {
  if (!selected.value || ui.trackToAdd === null || busy.value) return
  busy.value = true
  error.value = ''
  try {
    await api.addPlaylistTrack(selected.value, ui.trackToAdd)
    ui.trackToAdd = null
    ui.changed()
    ui.notify('已加入歌单')
  } catch (e) {
    serverError.value = e
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <AppDialog
    :open="ui.createPlaylistOpen"
    title="创建一个新歌单"
    @close="!busy && (ui.createPlaylistOpen = false)"
    ><form v-server-errors="serverError" @submit.prevent="create">
      <p class="muted">给喜欢的声音，一个小小的归处。</p>
      <label class="field"
        >歌单名称<input
          v-model="name"
          name="name"
          required
          maxlength="100"
          placeholder="例如：适合散步的时候听" /></label
      ><label class="field"
        >简介 <span class="optional">可选</span
        ><textarea
          v-model="description"
          name="bio"
          rows="3"
          maxlength="2000"
          placeholder="写下这个歌单的心情…"
        />
      </label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <footer class="dialog-actions">
        <button
          type="button"
          class="button secondary"
          :disabled="busy"
          @click="ui.createPlaylistOpen = false"
        >
          取消</button
        ><button class="button primary" :disabled="busy">
          {{ busy ? '创建中…' : '创建歌单' }}
        </button>
      </footer>
    </form></AppDialog
  >
  <AppDialog
    :open="ui.trackToAdd !== null"
    title="加入你的歌单"
    @close="!busy && (ui.trackToAdd = null)"
    ><form v-server-errors="serverError" @submit.prevent="add">
      <p v-if="loading" class="muted">正在读取歌单…</p>
      <label v-for="p in lists" :key="p.id" class="playlist-option"
        ><input v-model="selected" type="radio" name="playlist" :value="p.id" /><AppIcon
          name="ListMusic" /><span>{{ p.name }}</span
        ><AppIcon :name="p.isPublic ? 'Globe2' : 'LockKeyhole'" :size="15"
      /></label>
      <div v-if="!loading && !lists.length" class="empty-compact">
        <p>你还没有自己的歌单。</p>
        <button type="button" class="button secondary" @click="createFirstPlaylist">
          先创建一个歌单
        </button>
      </div>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <footer class="dialog-actions">
        <button
          type="button"
          class="button secondary"
          :disabled="busy"
          @click="ui.trackToAdd = null"
        >
          取消</button
        ><button class="button primary" :disabled="busy || selected === null || loading">
          {{ busy ? '添加中…' : '加入歌单' }}
        </button>
      </footer>
    </form></AppDialog
  >
  <AppDialog
    :open="!!ui.confirmation"
    :title="ui.confirmation?.title || '确认操作'"
    @close="ui.resolveConfirm(false)"
    ><p class="dialog-message">{{ ui.confirmation?.message }}</p>
    <footer class="dialog-actions">
      <button class="button secondary" @click="ui.resolveConfirm(false)">取消</button
      ><button class="button danger" @click="ui.resolveConfirm(true)">确认</button>
    </footer></AppDialog
  >
  <div class="toast-stack" aria-live="polite">
    <div v-for="toast in ui.toasts" :key="toast.id" class="toast" :class="toast.kind">
      <AppIcon
        :name="toast.kind === 'success' ? 'Check' : toast.kind === 'error' ? 'X' : 'Headphones'"
        :size="18"
      /><span>{{ toast.text }}</span>
    </div>
  </div>
</template>
