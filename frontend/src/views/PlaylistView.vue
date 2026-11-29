<script setup lang="ts">
import { vServerErrors } from '../composables/serverErrors'
const serverError = ref<unknown>(null)
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import { useResource } from '../composables/useResource'
import { useActions } from '../composables/useActions'
import { usePlayerStore } from '../stores/player'
import { useUiStore } from '../stores/ui'
import { errorMessage } from '../lib/format'
import AppDialog from '../components/AppDialog.vue'
import CoverArt from '../components/CoverArt.vue'
import AppIcon from '../components/AppIcon.vue'
import TrackList from '../components/TrackList.vue'
import ResourceState from '../components/ResourceState.vue'
const route = useRoute(),
  router = useRouter(),
  ui = useUiStore(),
  player = usePlayerStore(),
  { requireAuth, perform } = useActions(),
  id = computed(() => Number(route.params.id))
const resource = useResource(() => api.getPlaylist(id.value), [id])
const p = computed(() => resource.data.value?.playlist)
const editOpen = ref(false),
  addOpen = ref(false),
  name = ref(''),
  bio = ref(''),
  isPublic = ref(false),
  busy = ref(false),
  error = ref(''),
  query = ref(''),
  selected = ref<number | null>(null)
const choicePage = ref(1)
watch(
  query,
  () => {
    choicePage.value = 1
    selected.value = null
  },
  { flush: 'sync' },
)
watch(
  choicePage,
  () => {
    selected.value = null
  },
  { flush: 'sync' },
)
const choices = useResource(
  () => api.getTracks({ title: query.value, page: choicePage.value, pageSize: 20 }),
  [query, choicePage],
)
watch(editOpen, (open) => {
  if (open && p.value) {
    name.value = p.value.name
    bio.value = p.value.description
    isPublic.value = p.value.isPublic
    error.value = ''
    serverError.value = null
  }
})
watch(addOpen, () => {
  selected.value = null
  error.value = ''
  serverError.value = null
  query.value = ''
  choicePage.value = 1
})
async function save() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  serverError.value = null
  try {
    await api.updatePlaylist(id.value, {
      name: name.value,
      description: bio.value,
      isPublic: isPublic.value,
    })
    editOpen.value = false
    ui.changed()
    ui.notify('歌单资料已更新')
  } catch (e) {
    serverError.value = e
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function favorite() {
  if (!requireAuth() || !p.value || busy.value) return
  busy.value = true
  await perform(
    () => (p.value!.isFavorite ? api.cancelFavorite(id.value) : api.favoritePlaylist(id.value)),
    p.value.isFavorite ? '已取消收藏' : '已收藏这张歌单',
  )
  busy.value = false
}
async function remove(trackId: number) {
  if (await ui.confirm('从歌单移除这首音乐？', '只会移除歌单条目，音乐本身会保留。'))
    await perform(() => api.removePlaylistTrack(id.value, trackId), '已从歌单移除')
}
async function move(trackId: number, direction: -1 | 1) {
  if (busy.value) return
  busy.value = true
  await perform(() => api.movePlaylistTrack(id.value, trackId, direction), '歌曲顺序已更新')
  busy.value = false
}
async function add() {
  if (selected.value === null || busy.value) return
  busy.value = true
  error.value = ''
  serverError.value = null
  try {
    await api.addPlaylistTrack(id.value, selected.value)
    addOpen.value = false
    ui.changed()
    ui.notify('音乐已加入歌单')
  } catch (e) {
    serverError.value = e
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function del() {
  if (await ui.confirm('删除这张歌单？', '歌单中的条目和收藏记录会一起删除，音乐本身会保留。')) {
    if (await perform(() => api.deletePlaylist(id.value), '歌单已删除'))
      await router.push('/me?tab=playlists')
  }
}
</script>
<template>
  <RouterLink to="/playlists" class="back-link"
    ><AppIcon name="ChevronLeft" :size="16" />浏览歌单</RouterLink
  ><ResourceState
    :loading="resource.loading.value"
    :error="resource.error.value"
    @retry="resource.load"
    ><template v-if="p"
      ><section class="detail-hero">
        <CoverArt class="detail-cover" :variant="p.artwork" />
        <div class="detail-copy">
          <p class="eyebrow">PLAYLIST / 歌单</p>
          <h1>{{ p.name }}</h1>
          <p class="detail-description">{{ p.description || '把喜欢的声音，放在一起。' }}</p>
          <div class="detail-meta">
            <span>{{ p.creator.name }}</span><span
              ><AppIcon :name="p.isPublic ? 'Globe2' : 'LockKeyhole'" :size="14" />{{
                p.isPublic ? '公开歌单' : '私有歌单'
              }}</span
            ><span>{{ resource.data.value?.tracks.length || 0 }} 首可播放音乐</span>
          </div>
          <div class="button-row">
            <button
              class="button primary"
              :disabled="!resource.data.value?.tracks.length"
              @click="player.play(resource.data.value!.tracks[0]!, resource.data.value!.tracks)"
            >
              <AppIcon name="Play" :size="16" />播放全部</button
            ><button
              v-if="p.isPublic || p.isFavorite"
              class="button secondary"
              :disabled="busy"
              @click="favorite"
            >
              <AppIcon name="Heart" :size="17" />{{ p.isFavorite ? '已收藏' : '收藏歌单' }}</button
            ><button v-if="p.canEdit" class="button ghost" @click="editOpen = true">
              <AppIcon name="Pencil" :size="16" />编辑歌单
            </button>
          </div>
        </div>
      </section>
      <section class="panel playlist-contents">
        <div class="section-heading">
          <h2>歌单里的声音</h2>
          <div class="button-row">
            <button v-if="p.canEdit" class="button secondary small-button" @click="addOpen = true">
              <AppIcon name="Plus" :size="16" />添加音乐</button
            ><button v-if="p.canDelete" class="icon-button" aria-label="删除歌单" @click="del">
              <AppIcon name="Trash2" :size="17" />
            </button>
          </div>
        </div>
        <p v-if="p.canEdit" class="section-caption">
          用上下按钮调整顺序，未通过审核的音乐暂不展示。
        </p>
        <ResourceState
          :empty="!resource.data.value?.tracks.length"
          message="这张歌单，还在等待第一首音乐"
          ><TrackList
            :items="resource.data.value?.tracks || []"
            :editable="p.canEdit"
            @move="move"
            @remove="remove"
        /></ResourceState></section></template></ResourceState
  ><AppDialog :open="editOpen" title="编辑歌单" @close="!busy && (editOpen = false)"
    ><form v-server-errors="serverError" @submit.prevent="save">
      <label class="field"
        >歌单名称<input v-model="name" name="name" required maxlength="100" /></label
      ><label class="field"
        >歌单简介<textarea v-model="bio" name="bio" rows="3" maxlength="2000" /></label
      ><label class="check-field"
        ><input v-model="isPublic" type="checkbox" />公开歌单，让其他人也能发现</label
      >
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <footer class="dialog-actions">
        <button class="button secondary" type="button" @click="editOpen = false">取消</button
        ><button class="button primary" :disabled="busy">
          {{ busy ? '保存中…' : '保存修改' }}
        </button>
      </footer>
    </form></AppDialog
  ><AppDialog :open="addOpen" title="把喜欢的音乐放进来" @close="!busy && (addOpen = false)"
    ><form v-server-errors="serverError" @submit.prevent="add">
      <label class="field"
        >搜索曲名<input v-model="query" placeholder="输入曲名查找音乐" maxlength="100"
      /></label>
      <p v-if="choices.loading.value" class="muted">正在查找音乐…</p>
      <label v-else class="field"
        >选择音乐<select v-model="selected" required>
          <option :value="null" disabled>请选择一首音乐</option>
          <option v-for="t in choices.data.value?.items" :key="t.id" :value="t.id">
            {{ t.title }} · {{ t.artists.map((a) => a.name).join(' / ') }}
          </option>
        </select></label
      >
      <div class="button-row">
        <button
          type="button"
          class="button secondary"
          :disabled="choicePage <= 1 || choices.loading.value"
          @click="choicePage--"
        >
          上一页音乐</button
        ><span
          >第 {{ choicePage }} 页，共
          {{ Math.ceil((choices.data.value?.total || 0) / 20) }} 页</span
        ><button
          type="button"
          class="button secondary"
          :disabled="choices.loading.value || choicePage * 20 >= (choices.data.value?.total || 0)"
          @click="choicePage++"
        >
          下一页音乐
        </button>
      </div>
      <p v-if="choices.error.value" class="form-error">{{ choices.error.value }}</p>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <footer class="dialog-actions">
        <button class="button secondary" type="button" @click="addOpen = false">取消</button
        ><button
          class="button primary"
          :disabled="busy || selected === null || choices.loading.value || !!choices.error.value"
        >
          {{ busy ? '添加中…' : '添加音乐' }}
        </button>
      </footer>
    </form></AppDialog
  >
</template>
