<script setup lang="ts">
import { vServerErrors } from '../composables/serverErrors'
const serverError = ref<unknown>(null)
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, isMock } from '../api'
import { useResource } from '../composables/useResource'
import { useActions } from '../composables/useActions'
import { useAuthStore } from '../stores/auth'
import { usePlayerStore } from '../stores/player'
import { useUiStore } from '../stores/ui'
import { date, duration, statusNames, errorMessage } from '../lib/format'
import AppIcon from '../components/AppIcon.vue'
import CoverArt from '../components/CoverArt.vue'
import ResourceState from '../components/ResourceState.vue'
const route = useRoute(),
  router = useRouter(),
  auth = useAuthStore(),
  player = usePlayerStore(),
  ui = useUiStore(),
  { requireAuth, perform } = useActions()
const id = computed(() => Number(route.params.id)),
  scope = computed(() =>
    route.path.startsWith('/me/')
      ? ('owned' as const)
      : auth.user?.role === 'admin'
        ? ('admin' as const)
        : ('public' as const),
  )
const track = useResource(() => api.getTrack(id.value, scope.value), [id, scope]),
  comments = useResource(() => api.getComments(id.value), [id])
const content = ref(''),
  busy = ref(false),
  formError = ref('')
async function submit() {
  if (!requireAuth() || busy.value) return
  busy.value = true
  formError.value = ''
  serverError.value = null
  try {
    await api.addComment(id.value, content.value)
    content.value = ''
    ui.changed()
    ui.notify('你的声音，已被听见')
  } catch (e) {
    serverError.value = e
    formError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function remove(commentId: number) {
  if (await ui.confirm('删除这条评论？', '删除后将无法恢复。'))
    await perform(() => api.deleteComment(commentId), '评论已删除')
}
</script>
<template>
  <button class="back-link" @click="router.back()">
    <AppIcon name="ChevronLeft" :size="16" />返回</button
  ><ResourceState :loading="track.loading.value" :error="track.error.value" @retry="track.load"
    ><template v-if="track.data.value"
      ><section class="detail-hero">
        <CoverArt class="detail-cover" :variant="track.data.value.artwork" />
        <div class="detail-copy">
          <p class="eyebrow">{{ scope === 'owned' ? '我的音乐' : 'SINGLE / 音乐详情' }}</p>
          <h1>{{ track.data.value.title }}</h1>
          <p class="detail-artists">
            {{ track.data.value.artists.map((a) => a.name).join(' / ') || '未填写歌手' }}
          </p>
          <div class="detail-meta">
            <span>{{ track.data.value.album?.name || '单曲' }}</span><span>{{
              duration(track.data.value.durationSeconds)
            }}</span
            ><span class="status" :class="`status-${track.data.value.status}`">{{
              statusNames[track.data.value.status]
            }}</span>
          </div>
          <div class="tag-filters small">
            <span v-for="g in track.data.value.tags" :key="g.id">{{ g.name }}</span>
          </div>
          <div class="button-row">
            <button
              class="button primary"
              @click="player.play(track.data.value!, [track.data.value!], scope)"
            >
              <AppIcon name="Play" :size="17" />{{
                scope === 'owned' ? '试听音乐' : '播放音乐'
              }}</button
            ><button
              v-if="track.data.value.status === 'approved'"
              class="button secondary"
              @click="requireAuth() && (ui.trackToAdd = id)"
            >
              <AppIcon name="ListPlus" :size="18" />加入歌单</button
            ><RouterLink v-if="track.data.value.canEdit" :to="`/upload/${id}`" class="button ghost"
              ><AppIcon name="Pencil" :size="16" />编辑资料</RouterLink
            >
          </div>
        </div>
      </section>
      <p v-if="isMock" class="subtle-note">本页为原创演示音乐，音频为本地合成的试听片段。</p>
      <div v-if="track.data.value.reviewComment" class="notice">
        <strong>审核意见</strong>
        <p>{{ track.data.value.reviewComment }}</p>
      </div>
      <div class="detail-information">
        <span>上传者：{{ track.data.value.uploader.name }}</span
        ><span>发布于 {{ date(track.data.value.createdAt) }}</span>
      </div>
      <section class="comments-section">
        <div class="section-heading">
          <h2>
            听完，想说些什么？ <span class="count">{{ comments.data.value?.length || 0 }}</span>
          </h2>
        </div>
        <form
          v-server-errors="serverError"
          v-if="auth.user && track.data.value.status === 'approved'"
          class="comment-form"
          @submit.prevent="submit"
        >
          <label class="sr-only" for="comment-content">评论内容</label
          ><textarea
            id="comment-content"
            v-model="content"
            name="content"
            rows="3"
            maxlength="1000"
            required
            placeholder="分享此刻的心情，或是这首歌的故事…"
          />
          <div class="comment-form-footer">
            <span class="muted">{{ content.length }} / 1000</span
            ><button class="button primary" :disabled="busy || !content.trim()">
              {{ busy ? '发表中…' : '发表评论' }}
            </button>
          </div>
          <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
        </form>
        <div v-else-if="!auth.user" class="login-prompt">
          <p>登录后，和大家交换一段心情。</p>
          <RouterLink
            :to="{ path: '/login', query: { next: route.fullPath } }"
            class="button secondary"
            >去登录</RouterLink
          >
        </div>
        <p v-else class="notice">音乐尚未公开，暂时不能新增评论。</p>
        <ResourceState
          :loading="comments.loading.value"
          :error="comments.error.value"
          :empty="!comments.data.value?.length"
          message="还没有评论，来留下第一段心情吧"
          @retry="comments.load"
          ><article v-for="c in comments.data.value" :key="c.id" class="comment-item">
            <span class="avatar pale">{{ c.author.name.slice(0, 1) }}</span>
            <div>
              <header>
                <strong>{{ c.author.name }}</strong><span>{{ date(c.createdAt) }}</span>
              </header>
              <p>{{ c.content }}</p>
            </div>
            <button
              v-if="c.canDelete"
              class="icon-button"
              :aria-label="`删除评论 ${c.id}`"
              @click="remove(c.id)"
            >
              <AppIcon name="Trash2" :size="16" />
            </button></article
        ></ResourceState></section></template
  ></ResourceState>
</template>
