<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { vServerErrors } from '../composables/serverErrors'
import { api, isMock } from '../api'
import { useResource } from '../composables/useResource'
import { useAuthStore } from '../stores/auth'
import { useUiStore } from '../stores/ui'
import { errorMessage } from '../lib/format'
import AppIcon from '../components/AppIcon.vue'
import ResourceState from '../components/ResourceState.vue'
const serverError = ref<unknown>(null)
const route = useRoute(),
  router = useRouter(),
  auth = useAuthStore(),
  ui = useUiStore(),
  id = computed(() => (route.params.id ? Number(route.params.id) : undefined))
const catalog = useResource(() => api.getCatalog()),
  title = ref(''),
  artistIds = ref<number[]>([]),
  tagIds = ref<number[]>([]),
  albumId = ref<number | null>(null),
  artistQuery = ref(''),
  albumQuery = ref(''),
  tagQuery = ref(''),
  file = ref<File>(),
  preview = ref(''),
  uploadProgress = ref<number | null>(null),
  busy = ref(false),
  error = ref(''),
  loading = ref(false),
  loadError = ref('')
const filteredArtists = computed(() => {
  const list = catalog.data.value?.artists || []
  const q = artistQuery.value.trim().toLowerCase()
  return q ? list.filter((a) => a.name.toLowerCase().includes(q)) : list
})
const selectedArtists = computed(() =>
  (catalog.data.value?.artists || []).filter((a) => artistIds.value.includes(a.id)),
)
const filteredAlbums = computed(() => {
  const list = catalog.data.value?.albums || []
  const q = albumQuery.value.trim().toLowerCase()
  if (!q) return list
  return list.filter((a) => a.id === albumId.value || a.name.toLowerCase().includes(q))
})
const filteredTags = computed(() => {
  const list = catalog.data.value?.tags || []
  const q = tagQuery.value.trim().toLowerCase()
  return q ? list.filter((g) => g.name.toLowerCase().includes(q)) : list
})
function removeArtist(artistId: number) {
  artistIds.value = artistIds.value.filter((x) => x !== artistId)
}
async function load() {
  title.value = ''
  artistIds.value = []
  tagIds.value = []
  albumId.value = null
  artistQuery.value = ''
  albumQuery.value = ''
  tagQuery.value = ''
  file.value = undefined
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = ''
  error.value = ''
  serverError.value = null
  loadError.value = ''
  if (id.value) {
    loading.value = true
    try {
      const t = await api.getTrack(id.value, 'owned')
      title.value = t.title
      artistIds.value = t.artistIds
      tagIds.value = t.tagIds
      albumId.value = t.albumId
    } catch (e) {
      loadError.value = errorMessage(e)
    } finally {
      loading.value = false
    }
  }
}
watch(id, () => void load(), { immediate: true })
function selectAudio(files?: FileList | null) {
  if (busy.value || !files?.length) return
  error.value = ''
  serverError.value = null
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = ''
  file.value = undefined
  const selected = files[0]
  if (files.length !== 1 || !selected) {
    error.value = '每次请选择一个音频文件'
    return
  }
  if (!/\.(mp3|flac|wav)$/i.test(selected.name)) {
    error.value = '请选择 MP3、FLAC 或 WAV 音频'
    return
  }
  if (!selected.size || selected.size > 52428800) {
    error.value = '音频必须大于 0，且不超过 50 MiB'
    return
  }
  file.value = selected
  preview.value = URL.createObjectURL(selected)
}
function choose(event: Event) {
  const input = event.target as HTMLInputElement
  selectAudio(input.files)
  input.value = ''
}
async function submit() {
  if (busy.value) return
  if (!id.value && !file.value) {
    error.value = '请先选择音频文件'
    return
  }
  busy.value = true
  uploadProgress.value = null
  error.value = ''
  serverError.value = null
  try {
    const t = await api.saveTrack(
      {
        title: title.value,
        artistIds: artistIds.value,
        albumId: albumId.value,
        tagIds: tagIds.value,
        file: file.value,
      },
      id.value,
      (percent) => { uploadProgress.value = percent },
    )
    ui.changed()
    ui.notify(id.value ? '资料已更新，音乐重新进入待审核' : '已提交，等待审核')
    await router.push(`/me/tracks/${t.id}`)
  } catch (e) {
    serverError.value = e
    error.value = errorMessage(e)
  } finally {
    busy.value = false
    uploadProgress.value = null
  }
}
onBeforeUnmount(() => {
  if (preview.value) URL.revokeObjectURL(preview.value)
})
function retry() {
  void load()
  void catalog.load()
}
</script>
<template>
  <section class="page-intro">
    <div>
      <p class="eyebrow">UPLOAD TRACK</p>
      <h1>{{ id ? '编辑音乐资料' : '上传音乐' }}</h1>
      <p class="muted">
        {{ id ? '更新资料后将重新进入待审核状态' : '上传音频文件并填写基本资料，审核通过后公开播放' }}
      </p>
    </div>
  </section>
  <ResourceState
    :loading="loading || catalog.loading.value"
    :error="loadError || catalog.error.value"
    @retry="retry"
    ><form v-server-errors="serverError" class="upload-layout" @submit.prevent="submit">
      <section class="panel upload-form">
        <template v-if="!id"
          ><h2>上传音频文件</h2>
          <label class="upload-dropzone" :class="{ chosen: !!file }" @dragover.prevent @drop.prevent="selectAudio($event.dataTransfer?.files)"
            ><input
              type="file"
              name="audio"
              accept=".mp3,.flac,.wav,audio/mpeg,audio/flac,audio/wav"
              aria-label="选择音频文件"
              :disabled="busy"
              @change="choose"
            /><span class="upload-symbol"
              ><AppIcon :name="file ? 'Check' : 'Upload'" :size="28" /></span
            ><strong>{{ file?.name || '拖入音频文件，或点击选择' }}</strong
            ><span>{{
              file
                ? `${(file.size / 1024 / 1024).toFixed(2)} MiB · 点击可重新选择`
                : '支持 MP3、FLAC、WAV，最大 50 MiB'
            }}</span></label
          ><audio
            v-if="preview"
            :src="preview"
            controls
            preload="metadata"
            class="file-preview"
            aria-label="本地音频预览" />
          <div class="form-divider"
        /></template>
        <h2>音乐资料</h2>
        <label class="field"
          >曲名 <span class="required">*</span
          ><input
            v-model="title"
            name="name"
            required
            maxlength="100"
            placeholder="输入曲名"
        /></label>
        <fieldset class="field">
          <legend>
            歌手 <span class="optional">可多选（已选 {{ artistIds.length }} 位）</span>
          </legend>
          <div class="picker-search">
            <AppIcon name="Search" :size="15" /><input
              v-model="artistQuery"
              type="search"
              aria-label="检索歌手"
              maxlength="100"
              placeholder="输入歌手名快速检索…"
            />
          </div>
          <div v-if="selectedArtists.length" class="selected-chips" aria-label="已选歌手">
            <button
              v-for="a in selectedArtists"
              :key="a.id"
              type="button"
              class="selected-chip"
              @click="removeArtist(a.id)"
            >
              {{ a.name }}<AppIcon name="X" :size="13" />
            </button>
          </div>
          <div v-if="filteredArtists.length" class="option-chips option-chips-scroll">
            <label
              v-for="a in filteredArtists"
              :key="a.id"
              :class="{ checked: artistIds.includes(a.id) }"
              ><input v-model="artistIds" name="artist_ids" type="checkbox" :value="a.id" />{{
                a.name
              }}</label
            >
          </div>
          <p v-else class="muted picker-empty">
            未找到匹配的歌手；若库中暂未收录，可先留空提交并联系管理员补充<template
              v-if="auth.user?.role === 'admin'"
              >（<RouterLink to="/admin/catalog">前往基础资料新增</RouterLink>）</template
            >
          </p>
        </fieldset>
        <div class="field">
          <label class="field-inline-label" for="upload-album">所属专辑</label>
          <div class="picker-search">
            <AppIcon name="Search" :size="15" /><input
              v-model="albumQuery"
              type="search"
              aria-label="检索专辑"
              maxlength="100"
              placeholder="输入专辑名筛选下拉列表…"
            />
          </div>
          <select id="upload-album" v-model="albumId" name="album_id">
            <option :value="null">单曲，暂无专辑</option>
            <option v-for="a in filteredAlbums" :key="a.id" :value="a.id">
              {{ a.name }}
            </option>
          </select>
        </div>
        <fieldset class="field">
          <legend>
            音乐标签 <span class="optional">可多选（已选 {{ tagIds.length }} 个）</span>
          </legend>
          <div class="picker-search">
            <AppIcon name="Search" :size="15" /><input
              v-model="tagQuery"
              type="search"
              aria-label="检索标签"
              maxlength="50"
              placeholder="输入标签名快速检索…"
            />
          </div>
          <div v-if="filteredTags.length" class="option-chips option-chips-scroll">
            <label
              v-for="g in filteredTags"
              :key="g.id"
              :class="{ checked: tagIds.includes(g.id) }"
              ><input v-model="tagIds" name="tag_ids" type="checkbox" :value="g.id" />{{
                g.name
              }}</label
            >
          </div>
          <p v-else class="muted picker-empty">未找到匹配的标签</p>
        </fieldset>
        <p v-if="id" class="notice">保存后会重新进入待审核，审核通过前暂停公开播放。</p>
        <div v-if="busy && !id" role="status">
          <span>{{ isMock ? '正在处理音频…' : uploadProgress === 100 ? '音频已发送，正在等待服务器处理…' : '正在上传音频…' }}</span>
          <template v-if="uploadProgress !== null">
            <progress aria-label="音频上传进度" :value="uploadProgress" max="100" />
            <span>{{ uploadProgress }}%</span>
          </template>
        </div>
        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        <div class="button-row">
          <button class="button primary" :disabled="busy">
            {{ busy ? '正在提交…' : id ? '保存并重新提交' : '提交审核' }}</button><RouterLink
            to="/me?tab=tracks"
            class="button secondary"
            >返回我的上传</RouterLink
          >
        </div>
      </section>
      <aside class="upload-tips">
        <AppIcon name="Headphones" :size="30" />
        <h3>上传说明</h3>
        <p>请上传拥有合法权限的音频，并填写准确资料</p>
        <p>歌手、专辑与标签由管理员统一维护，暂未收录时可先留空提交</p>
        <p>提交后进入待审核，通过后即可公开检索、播放和加入歌单</p>
        <p v-if="id">当前版本仅支持修改曲名和关联资料，暂不支持替换音频或自行删除</p>
        <div v-if="isMock" class="demo-explanation">
          <strong>当前为演示模式</strong>
          <p>资料仅保存在本地浏览器演示数据中，音频不会上传至服务器</p>
        </div>
      </aside>
    </form></ResourceState
  >
</template>
