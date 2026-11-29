<script setup lang="ts">
import { vServerErrors } from '../composables/serverErrors'
const serverError = ref<unknown>(null)
import { computed, ref, watch, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, isMock } from '../api'
import { useResource } from '../composables/useResource'
import { useUiStore } from '../stores/ui'
import { errorMessage } from '../lib/format'
import AppIcon from '../components/AppIcon.vue'
import ResourceState from '../components/ResourceState.vue'
const route = useRoute(),
  router = useRouter(),
  ui = useUiStore(),
  id = computed(() => (route.params.id ? Number(route.params.id) : undefined))
const catalog = useResource(() => api.getCatalog()),
  title = ref(''),
  artistIds = ref<number[]>([]),
  tagIds = ref<number[]>([]),
  albumId = ref<number | null>(null),
  file = ref<File>(),
  preview = ref(''),
  busy = ref(false),
  error = ref(''),
  loading = ref(false),
  loadError = ref('')
async function load() {
  title.value = ''
  artistIds.value = []
  tagIds.value = []
  albumId.value = null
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
function choose(event: Event) {
  const input = event.target as HTMLInputElement
  const selected = input.files?.[0]
  error.value = ''
  serverError.value = null
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = ''
  file.value = undefined
  if (!selected) return
  if (!/\.(mp3|flac|wav)$/i.test(selected.name)) {
    error.value = '请选择 MP3、FLAC 或 WAV 音频'
    input.value = ''
    return
  }
  if (!selected.size || selected.size > 52428800) {
    error.value = '音频必须大于 0，且不超过 50 MiB'
    input.value = ''
    return
  }
  file.value = selected
  preview.value = URL.createObjectURL(selected)
}
async function submit() {
  if (busy.value) return
  if (!id.value && !file.value) {
    error.value = '请先选择音频文件'
    return
  }
  busy.value = true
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
    )
    ui.changed()
    ui.notify(id.value ? '资料已更新，音乐重新进入待审核' : '已提交，等待审核')
    await router.push(`/me/tracks/${t.id}`)
  } catch (e) {
    serverError.value = e
    error.value = errorMessage(e)
  } finally {
    busy.value = false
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
      <p class="eyebrow">SHARE YOUR SOUND</p>
      <h1>{{ id ? '编辑音乐资料' : '把你的声音，分享出来' }}</h1>
      <p class="muted">
        {{ id ? '更新资料后，音乐会重新进入待审核状态。' : '每一段旋律，都值得被认真听见。' }}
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
          ><h2>选择你的音频</h2>
          <label class="upload-dropzone" :class="{ chosen: !!file }"
            ><input
              type="file"
              name="audio"
              accept=".mp3,.flac,.wav,audio/mpeg,audio/flac,audio/wav"
              aria-label="选择音频文件"
              @change="choose"
            /><span class="upload-symbol"
              ><AppIcon :name="file ? 'Check' : 'Upload'" :size="28" /></span
            ><strong>{{ file?.name || '点击选择音频文件' }}</strong
            ><span>{{
              file
                ? `${(file.size / 1024 / 1024).toFixed(2)} MiB · 点击可重新选择`
                : '支持 MP3、FLAC、WAV，最大 50 MiB'
            }}</span></label
          ><audio
            v-if="preview"
            :src="preview"
            controls
            class="file-preview"
            aria-label="本地音频预览" />
          <div class="form-divider"
        /></template>
        <h2>告诉我们，关于这首音乐</h2>
        <label class="field"
          >曲名 <span class="required">*</span
          ><input
            v-model="title"
            name="name"
            required
            maxlength="100"
            placeholder="为这首音乐写下名字"
        /></label>
        <fieldset class="field">
          <legend>歌手 <span class="optional">可多选</span></legend>
          <div class="option-chips">
            <label
              v-for="a in catalog.data.value?.artists"
              :key="a.id"
              :class="{ checked: artistIds.includes(a.id) }"
              ><input v-model="artistIds" name="artist_ids" type="checkbox" :value="a.id" />{{
                a.name
              }}</label
            >
          </div>
        </fieldset>
        <label class="field"
          >所属专辑<select v-model="albumId" name="album_id">
            <option :value="null">单曲，暂无专辑</option>
            <option v-for="a in catalog.data.value?.albums" :key="a.id" :value="a.id">
              {{ a.name }}
            </option>
          </select></label
        >
        <fieldset class="field">
          <legend>音乐标签 <span class="optional">可多选</span></legend>
          <div class="option-chips">
            <label
              v-for="g in catalog.data.value?.tags"
              :key="g.id"
              :class="{ checked: tagIds.includes(g.id) }"
              ><input v-model="tagIds" name="tag_ids" type="checkbox" :value="g.id" />{{
                g.name
              }}</label
            >
          </div>
        </fieldset>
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
        <h3>分享之前的小提醒</h3>
        <p>请分享你拥有相应权利的音频，并填写准确资料。</p>
        <p>歌手与标签目前均可留空；专辑可选择单曲。</p>
        <p>提交后先进入待审核，通过后大家就能搜索、播放和加入歌单。</p>
        <p v-if="id">本版仅修改曲名及关联资料，音频替换与自行删除暂不提供。</p>
        <div v-if="isMock" class="demo-explanation">
          <strong>当前为演示模式</strong>
          <p>资料保存在本地演示数据中，所选音频仅在当前页面会话内试听，不会上传到服务器。</p>
        </div>
      </aside>
    </form></ResourceState
  >
</template>
