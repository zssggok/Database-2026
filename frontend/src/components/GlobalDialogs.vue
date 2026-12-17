<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { vServerErrors } from '../composables/serverErrors'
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
  createError = ref(''),
  createServerError = ref<unknown>(null),
  addError = ref(''),
  addServerError = ref<unknown>(null),
  busy = ref(false),
  lists = ref<PlaylistView[]>([]),
  selected = ref<number | null>(null),
  loading = ref(false)
let loadSeq = 0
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
      createError.value = ''
      createServerError.value = null
    }
  },
)
watch(
  () => ui.trackToAdd,
  async (id) => {
    const seq = ++loadSeq
    addError.value = ''
    addServerError.value = null
    if (id === null) return
    selected.value = null
    loading.value = true
    try {
      const result = await api.getMyPlaylists()
      if (seq !== loadSeq) return
      lists.value = result
      selected.value = lists.value[0]?.id ?? null
    } catch (e) {
      if (seq !== loadSeq) return
      addServerError.value = e
      addError.value = errorMessage(e)
    } finally {
      if (seq === loadSeq) loading.value = false
    }
  },
)
async function create() {
  if (busy.value) return
  busy.value = true
  createError.value = ''
  createServerError.value = null
  try {
    const p = await api.createPlaylist(name.value, description.value)
    ui.createPlaylistOpen = false
    ui.changed()
    ui.notify('歌单已创建，默认仅自己可见')
    await router.push(`/playlists/${p.id}`)
  } catch (e) {
    createServerError.value = e
    createError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function add() {
  if (!selected.value || ui.trackToAdd === null || busy.value) return
  busy.value = true
  addError.value = ''
  addServerError.value = null
  try {
    await api.addPlaylistTrack(selected.value, ui.trackToAdd)
    ui.trackToAdd = null
    ui.changed()
    ui.notify('已加入歌单')
  } catch (e) {
    addServerError.value = e
    addError.value = errorMessage(e)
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
    ><form v-server-errors="createServerError" @submit.prevent="create">
      <p class="muted">新建歌单默认私有，创建后可随时改为公开</p>
      <label class="field"
        >歌单名称<input
          v-model="name"
          name="name"
          required
          maxlength="100"
          placeholder="例如：日常常听 / 轻音乐合集" /></label
      ><label class="field"
        >简介 <span class="optional">可选</span
        ><textarea
          v-model="description"
          name="bio"
          rows="3"
          maxlength="2000"
          placeholder="简单介绍一下这个歌单"
        />
      </label>
      <p v-if="createError" class="form-error" role="alert">{{ createError }}</p>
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
    title="加入我的歌单"
    @close="!busy && (ui.trackToAdd = null)"
    ><form v-server-errors="addServerError" @submit.prevent="add">
      <p v-if="loading" class="muted">正在读取歌单…</p>
      <label v-for="p in lists" :key="p.id" class="playlist-option"
        ><input v-model="selected" type="radio" name="track_id" :value="p.id" /><AppIcon
          name="ListMusic" /><span>{{ p.name }}</span
        ><AppIcon :name="p.isPublic ? 'Globe2' : 'LockKeyhole'" :size="15"
      /></label>
      <div v-if="!loading && !lists.length" class="empty-compact">
        <p>还没有创建过歌单</p>
        <button type="button" class="button secondary" @click="createFirstPlaylist">
          先创建一个歌单
        </button>
      </div>
      <p v-if="addError" class="form-error" role="alert">{{ addError }}</p>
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
