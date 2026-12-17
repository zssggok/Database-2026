<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { vServerErrors } from '../composables/serverErrors'
import { api } from '../api'
import { useResource } from '../composables/useResource'
import { useActions } from '../composables/useActions'
import { usePlayerStore } from '../stores/player'
import { useUiStore } from '../stores/ui'
import { ambientStyle, duration, errorMessage } from '../lib/format'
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
  editError = ref(''),
  editServerError = ref<unknown>(null),
  addError = ref(''),
  addServerError = ref<unknown>(null),
  query = ref(''),
  debouncedQuery = ref(''),
  selected = ref<number | null>(null)
const batchAdd = ref<{ id: number; title: string }[]>([])
const removing = ref(false)
const batchRemove = ref<number[]>([])
const totalDuration = computed(() => resource.data.value?.tracks.reduce((sum, track) => sum + track.durationSeconds, 0) || 0)
const choicePage = ref(1)
let queryTimer: ReturnType<typeof setTimeout> | undefined
watch(query, (value) => {
  clearTimeout(queryTimer)
  if (!value.trim()) {
    debouncedQuery.value = ''
    return
  }
  queryTimer = setTimeout(() => {
    debouncedQuery.value = value
  }, 200)
})
onBeforeUnmount(() => clearTimeout(queryTimer))
watch(
  debouncedQuery,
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
  async () =>
    addOpen.value
      ? api.getTracks({ title: debouncedQuery.value, page: choicePage.value, pageSize: 20 })
      : null,
  [addOpen, debouncedQuery, choicePage],
)
watch(editOpen, (open) => {
  if (open && p.value) {
    name.value = p.value.name
    bio.value = p.value.description
    isPublic.value = p.value.isPublic
    editError.value = ''
    editServerError.value = null
  }
})
watch(addOpen, () => {
  batchAdd.value = []
  selected.value = null
  addError.value = ''
  addServerError.value = null
  query.value = ''
  debouncedQuery.value = ''
  choicePage.value = 1
})
watch(id, () => {
  removing.value = false
  batchRemove.value = []
  addOpen.value = false
  editOpen.value = false
})
function selectForRemoval(id: number) {
  batchRemove.value = batchRemove.value.includes(id)
    ? batchRemove.value.filter((entry) => entry !== id)
    : [...batchRemove.value, id]
}
function stageTrack() {
  const track = choices.data.value?.items.find(({ id }) => id === selected.value)
  if (!track || batchAdd.value.some(({ id }) => id === track.id)) return
  batchAdd.value = [...batchAdd.value, { id: track.id, title: track.title }]
  selected.value = null
}
async function removeSelected() {
  if (busy.value || !batchRemove.value.length) return
  busy.value = true
  const playlistId = id.value
  const ids = [...batchRemove.value]
  try {
    if (await ui.confirm(`从歌单移除 ${ids.length} 首音乐？`, '音乐仍会保留在曲库中')) {
      if (await perform(() => api.changePlaylistTracks(playlistId, 'remove', ids), '已移除所选音乐')) {
        batchRemove.value = []
        removing.value = false
      }
    }
  } finally {
    busy.value = false
  }
}
async function reorder(from: number, to: number) {
  if (busy.value || !p.value?.canEdit) return
  const tracks = resource.data.value?.tracks ?? []
  const source = tracks.find((track) => track.id === from)
  const target = tracks.find((track) => track.id === to)
  if (!source || !target || from === to) return
  busy.value = true
  try {
    if (!(await perform(() => api.changePlaylistTracks(id.value, 'reorder', [from, to], [source.position, target.position]), '歌曲顺序已更新'))) {
      await resource.load()
    }
  } finally {
    busy.value = false
  }
}
async function save() {
  if (busy.value) return
  busy.value = true
  editError.value = ''
  editServerError.value = null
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
    editServerError.value = e
    editError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function favorite() {
  if (!requireAuth() || !p.value || busy.value) return
  busy.value = true
  await perform(
    () => (p.value!.isFavorite ? api.cancelFavorite(id.value) : api.favoritePlaylist(id.value)),
    p.value.isFavorite ? '已取消收藏' : '已收藏该歌单',
  )
  busy.value = false
}
async function remove(trackId: number) {
  if (await ui.confirm('从歌单移除这首音乐？', '仅从歌单移除，不会删除音乐本身'))
    await perform(() => api.removePlaylistTrack(id.value, trackId), '已从歌单移除')
}
async function move(trackId: number, direction: -1 | 1) {
  if (busy.value) return
  busy.value = true
  await perform(() => api.movePlaylistTrack(id.value, trackId, direction), '歌曲顺序已更新')
  busy.value = false
}
async function add() {
  const ids = [...new Set([...batchAdd.value.map(({ id }) => id), ...(selected.value === null ? [] : [selected.value])])]
  if (!ids.length || busy.value) return
  busy.value = true
  addError.value = ''
  addServerError.value = null
  try {
    if (ids.length === 1) await api.addPlaylistTrack(id.value, ids[0]!)
    else await api.changePlaylistTracks(id.value, 'add', ids)
    addOpen.value = false
    ui.changed()
    ui.notify('音乐已加入歌单')
  } catch (e) {
    addServerError.value = e
    addError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function del() {
  if (await ui.confirm('删除这张歌单？', '歌单条目和收藏记录会一起删除，音乐本身会保留')) {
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
      ><section class="detail-hero ambient-hero" :style="ambientStyle(p.artwork, `playlist:${p.id}`)">
        <CoverArt class="detail-cover" :variant="p.artwork" :seed="`playlist:${p.id}`" :src="p.coverUrl" />
        <div class="detail-copy">
          <p class="eyebrow">PLAYLIST / 歌单</p>
          <h1>{{ p.name }}</h1>
          <p class="detail-description">{{ p.description || '暂无歌单简介' }}</p>
          <div class="detail-meta">
            <span>{{ p.creator.name }}</span><span
              ><AppIcon :name="p.isPublic ? 'Globe2' : 'LockKeyhole'" :size="14" />{{
                p.isPublic ? '公开歌单' : '私有歌单'
              }}</span
            ><span>{{ resource.data.value?.tracks.length || 0 }} 首可播放音乐</span>
            <span v-if="totalDuration">总时长 {{ duration(totalDuration) }}</span>
            <span v-if="p.favoriteCount !== null">{{ p.favoriteCount }} 次收藏</span>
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
          <h2>歌曲列表</h2>
          <div class="button-row">
            <button v-if="p.canEdit" class="button secondary small-button" @click="addOpen = true">
              <AppIcon name="Plus" :size="16" />添加音乐</button
            ><button v-if="p.canDelete" class="icon-button" aria-label="删除歌单" @click="del">
              <AppIcon name="Trash2" :size="17" />
            </button>
            <button v-if="p.canEdit" class="button ghost small-button" :disabled="busy" @click="removing = !removing; batchRemove = []">
              {{ removing ? '取消选择' : '批量移除' }}
            </button>
            <button v-if="removing" class="button secondary small-button" :disabled="busy || !batchRemove.length" @click="removeSelected">
              移除所选 {{ batchRemove.length }} 首
            </button>
          </div>
        </div>
        <p v-if="p.canEdit" class="section-caption">
          拖动曲目序号或使用上下按钮调整顺序
        </p>
        <ResourceState
          :empty="!resource.data.value?.tracks.length"
          message="歌单里还没有音乐"
          ><TrackList
            :items="resource.data.value?.tracks || []"
            :editable="p.canEdit"
            :reorderable="p.canEdit && !busy && !removing"
            :selected="removing ? batchRemove : undefined"
            @move="move"
            @remove="remove"
            @reorder="reorder"
            @select="selectForRemoval"
        /></ResourceState></section></template></ResourceState
  ><AppDialog :open="editOpen" title="编辑歌单" @close="!busy && (editOpen = false)"
    ><form v-server-errors="editServerError" @submit.prevent="save">
      <label class="field"
        >歌单名称<input v-model="name" name="name" required maxlength="100" /></label
      ><label class="field"
        >歌单简介<textarea v-model="bio" name="bio" rows="3" maxlength="2000" /></label
      ><label class="check-field"
        ><input v-model="isPublic" name="is_public" type="checkbox" />公开歌单，允许其他用户浏览和收藏</label
      >
      <p v-if="editError" class="form-error" role="alert">{{ editError }}</p>
      <footer class="dialog-actions">
        <button class="button secondary" type="button" @click="editOpen = false">取消</button
        ><button class="button primary" :disabled="busy">
          {{ busy ? '保存中…' : '保存修改' }}
        </button>
      </footer>
    </form></AppDialog
  ><AppDialog :open="addOpen" title="添加音乐到歌单" @close="!busy && (addOpen = false)"
    ><form v-server-errors="addServerError" @submit.prevent="add">
      <label class="field"
        >搜索曲名<input v-model="query" placeholder="输入曲名查找音乐" maxlength="100"
      /></label>
      <p v-if="choices.loading.value" class="muted">正在查找音乐…</p>
      <label v-else class="field"
        >选择音乐<select v-model="selected" name="track_id">
          <option :value="null" disabled>请选择一首音乐</option>
          <option v-for="t in choices.data.value?.items" :key="t.id" :value="t.id">
            {{ t.title }} · {{ t.artists.map((a) => a.name).join(' / ') }}
          </option>
        </select></label
      >
      <button type="button" class="button ghost" :disabled="busy || selected === null || batchAdd.some(({ id }) => id === selected)" @click="stageTrack">加入本次选择</button>
      <div v-if="batchAdd.length" class="selected-chips" aria-label="已选音乐">
        <span>已选 {{ batchAdd.length }} 首</span>
        <button v-for="track in batchAdd" :key="track.id" type="button" class="selected-chip" :disabled="busy"
          :aria-label="`取消选择 ${track.title}`" @click="batchAdd = batchAdd.filter(({ id }) => id !== track.id)">
          {{ track.title }}<AppIcon name="X" :size="13" />
        </button>
      </div>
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
          {{ Math.max(1, Math.ceil((choices.data.value?.total || 0) / 20)) }} 页</span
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
      <p v-if="addError" class="form-error" role="alert">{{ addError }}</p>
      <footer class="dialog-actions">
        <button class="button secondary" type="button" @click="addOpen = false">取消</button
        ><button
          class="button primary"
          :disabled="busy || (selected === null && !batchAdd.length) || choices.loading.value || !!choices.error.value"
        >
          {{ busy ? '添加中…' : '添加音乐' }}
        </button>
      </footer>
    </form></AppDialog
  >
</template>
