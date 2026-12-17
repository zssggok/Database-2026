<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { vServerErrors } from '../composables/serverErrors'
import { api } from '../api'
import type { UploadStatsDto, WirePage } from '../api/contracts'
import type { TrackStatus, Artist, Album, Tag } from '../types'
import { useResource } from '../composables/useResource'
import { usePlayerStore } from '../stores/player'
import { useUiStore } from '../stores/ui'
import { statusNames, errorMessage } from '../lib/format'
import ResourceState from '../components/ResourceState.vue'
import AppDialog from '../components/AppDialog.vue'
const route = useRoute(),
  player = usePlayerStore(),
  ui = useUiStore()
const section = computed(() => String(route.params.section)),
  status = ref<TrackStatus | ''>('pending'),
  trackQuery = ref(''),
  catalogQuery = ref(''),
  relationAlbumQuery = ref(''),
  relationArtistQuery = ref(''),
  userQuery = ref(''),
  busy = ref(false),
  error = ref(''),
  serverError = ref<unknown>(null),
  dialogError = ref(''),
  dialogServerError = ref<unknown>(null),
  page = ref(1)
type Counts = Record<TrackStatus | 'total', number>
interface LibraryStats {
  counts: Counts
  pending: { under_day: number; under_week: number; older: number }
  monthly: { month: string; count: number }[]
}
const resource = useResource(() => api.getAdminOverview())
const library = useResource(() => section.value === 'stats'
  ? api.adminRequest<LibraryStats>('/statistics/library')
  : Promise.resolve(null), [section])
const stats = useResource(async () => {
  if (section.value !== 'stats') return null
  const [tags, deleted, uploads] = await Promise.all([
    api.adminRequest<{ items: { tag: { id: number; name: string }; counts: Counts }[] }>(
      '/statistics/tags',
    ),
    api.adminRequest<{ counts: Counts }>('/statistics/deleted-uploads'),
    api.adminRequest<WirePage<UploadStatsDto>>(
      `/statistics/uploads?page=${page.value}&page_size=20`,
    ),
  ])
  return { tags: tags.items, deleted: deleted.counts, uploads }
}, [section, page])
const tracks = computed(() => {
  const q = trackQuery.value.trim().toLowerCase()
  return (
    resource.data.value?.tracks.filter(
      (t) =>
        (!status.value || t.status === status.value) &&
        (!q || t.title.toLowerCase().includes(q) || t.uploader.name.toLowerCase().includes(q)),
    ) || []
  )
})
const pending = computed(
  () => resource.data.value?.tracks.filter((t) => t.status === 'pending') || [],
)
const filteredCatalog = computed(() => {
  const list = resource.data.value?.catalog[catalogTab.value] || []
  const q = catalogQuery.value.trim().toLowerCase()
  return q ? list.filter((item) => item.name.toLowerCase().includes(q) || String(item.id) === q) : list
})
const filteredRelationAlbums = computed(() => {
  const list = resource.data.value?.catalog.albums || []
  const q = relationAlbumQuery.value.trim().toLowerCase()
  return q
    ? list.filter((a) => a.id === relationAlbum.value || a.name.toLowerCase().includes(q))
    : list
})
const filteredRelationArtists = computed(() => {
  const list = resource.data.value?.catalog.artists || []
  const q = relationArtistQuery.value.trim().toLowerCase()
  return q
    ? list.filter((a) => a.id === relationArtist.value || a.name.toLowerCase().includes(q))
    : list
})
const filteredUsers = computed(() => {
  const list = resource.data.value?.users || []
  const q = userQuery.value.trim().toLowerCase()
  return q
    ? list.filter(
        (u) =>
          u.id === grantId.value ||
          u.name.toLowerCase().includes(q) ||
          String(u.id ?? '').includes(q),
      )
    : list
})
const catalogTab = ref<'artists' | 'albums' | 'tags'>('artists'),
  editing = ref(false),
  editId = ref<number>(),
  reviewId = ref<number>(),
  reviewStatus = ref<'approved' | 'rejected'>('approved'),
  reviewComment = ref('')
const form = reactive({ name: '', bio: '', description: '', release_date: '' }),
  relationAlbum = ref<number>(),
  relationArtist = ref<number>(),
  grantId = ref<number>()
async function run(action: () => Promise<unknown>, message: string, inDialog = false) {
  if (busy.value) return
  busy.value = true
  if (inDialog) {
    dialogError.value = ''
    dialogServerError.value = null
  } else {
    error.value = ''
    serverError.value = null
  }
  try {
    await action()
    ui.changed()
    ui.notify(message)
    return true
  } catch (e) {
    if (inDialog) {
      dialogServerError.value = e
      dialogError.value = errorMessage(e)
    } else {
      serverError.value = e
      error.value = errorMessage(e)
    }
    return false
  } finally {
    busy.value = false
  }
}
function open(item?: Artist | Album | Tag) {
  editId.value = item?.id
  form.name = item?.name || ''
  form.bio = item && 'bio' in item ? item.bio || '' : ''
  form.description = item && 'description' in item ? item.description || '' : ''
  form.release_date = item && 'releaseDate' in item ? item.releaseDate || '' : ''
  dialogError.value = ''
  dialogServerError.value = null
  editing.value = true
}
watch(section, () => {
  error.value = ''
  serverError.value = null
  dialogError.value = ''
  dialogServerError.value = null
})
watch(catalogTab, () => {
  editing.value = false
  catalogQuery.value = ''
  error.value = ''
  serverError.value = null
  dialogError.value = ''
  dialogServerError.value = null
})
watch(editing, (isOpen) => {
  if (!isOpen) {
    dialogError.value = ''
    dialogServerError.value = null
  }
})
watch(reviewId, (val) => {
  if (val === undefined) {
    dialogError.value = ''
    dialogServerError.value = null
  }
})
async function save() {
  const kind = catalogTab.value
  const body =
    kind === 'artists'
      ? { name: form.name, bio: form.bio || null }
      : kind === 'albums'
        ? { name: form.name, bio: form.bio || null, release_date: form.release_date || null }
        : { name: form.name, description: form.description || null }
  if (
    await run(
      () =>
        api.adminRequest(`/${kind}${editId.value ? '/' + editId.value : ''}`, {
          method: editId.value ? 'PUT' : 'POST',
          body,
        }),
      '资料已保存',
      true,
    )
  )
    editing.value = false
}
async function removeCatalog(id: number) {
  if (await ui.confirm('删除资料？', '仍被音乐或专辑引用的资料无法删除'))
    await run(
      () => api.adminRequest(`/${catalogTab.value}/${id}`, { method: 'DELETE' }),
      '资料已删除',
    )
}
function openReview(id: number) {
  reviewId.value = id
  reviewComment.value = ''
  reviewStatus.value = 'approved'
  dialogError.value = ''
  dialogServerError.value = null
}
async function review() {
  if (
    await run(
      () =>
        api.adminRequest(`/tracks/${reviewId.value}/review`, {
          method: 'POST',
          body: { status: reviewStatus.value, comment: reviewComment.value || null },
        }),
      '审核已提交',
      true,
    )
  )
    reviewId.value = undefined
}
async function trackAction(id: number, action: 'offline' | 'delete') {
  if (
    await ui.confirm(
      action === 'offline' ? '下架音乐？' : '删除音乐？',
      action === 'offline'
        ? '下架后将不再公开播放'
        : '音乐及关联评论、歌单条目将被删除，无法恢复',
    )
  )
    await run(
      () =>
        api.adminRequest(`/tracks/${id}${action === 'offline' ? '/offline' : ''}`, {
          method: action === 'offline' ? 'POST' : 'DELETE',
        }),
      '操作已完成',
    )
}
async function relation(method: 'PUT' | 'DELETE') {
  if (relationAlbum.value && relationArtist.value)
    await run(
      () =>
        api.adminRequest(`/albums/${relationAlbum.value}/artists/${relationArtist.value}`, {
          method,
        }),
      '专辑歌手关系已更新',
    )
}
async function grant() {
  if (
    grantId.value &&
    (await ui.confirm('授予管理员权限？', '该用户将获得审核、删除内容和维护资料权限，且暂不支持降权'))
  )
    await run(
      () =>
        api.adminRequest(`/users/${grantId.value}/role`, {
          method: 'PUT',
          body: { role: 'admin' },
        }),
      '已授予管理员权限',
    )
}
</script>
<template>
  <section class="page-intro">
    <div>
      <p class="eyebrow">SHIYIN ADMIN</p>
      <h1>管理后台</h1>
      <p class="muted">内容审核、资料维护与数据统计</p>
    </div>
  </section>
  <nav class="tabs" aria-label="管理后台分类">
    <RouterLink to="/admin/reviews" :class="{ active: section === 'reviews' }">音乐审核</RouterLink
    ><RouterLink to="/admin/catalog" :class="{ active: section === 'catalog' }">基础资料</RouterLink
    ><RouterLink to="/admin/stats" :class="{ active: section === 'stats' }">数据统计</RouterLink
    ><RouterLink to="/admin/users" :class="{ active: section === 'users' }">用户权限</RouterLink>
  </nav>
  <p v-if="error" class="form-error" role="alert">
    {{ error }}
  </p>
  <ResourceState
    :loading="resource.loading.value"
    :error="resource.error.value"
    @retry="resource.load"
  >
    <section v-if="section === 'reviews'" class="panel">
      <div class="section-heading">
        <h2>{{ status === 'pending' ? '待审核音乐' : '音乐管理' }}</h2>
        <div class="button-row">
          <input
            v-model="trackQuery"
            type="search"
            class="compact-search"
            aria-label="检索曲名或上传者"
            maxlength="100"
            placeholder="搜索曲名或上传者…"
          /><select v-model="status" aria-label="审核状态">
            <option value="">全部状态</option>
            <option v-for="(label, key) in statusNames" :key="key" :value="key">{{ label }}</option>
          </select>
        </div>
      </div>
      <p class="muted">{{ pending.length }} 项待处理</p>
      <ResourceState :empty="!tracks.length" message="当前没有这一状态的音乐"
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
              <tr v-for="t in tracks" :key="t.id">
                <td>{{ t.title }}</td>
                <td>{{ t.uploader.name }}</td>
                <td>{{ statusNames[t.status] }}</td>
                <td>
                  <div class="button-row">
                    <button
                      class="text-button"
                      :disabled="busy"
                      @click="player.play(t, tracks, 'admin')"
                    >
                      试听</button
                    ><button
                      v-if="t.status === 'pending'"
                      class="text-button"
                      :disabled="busy"
                      @click="openReview(t.id)"
                    >
                      审核</button
                    ><button
                      v-if="t.status === 'approved'"
                      class="text-button"
                      :disabled="busy"
                      @click="trackAction(t.id, 'offline')"
                    >
                      下架</button
                    ><button
                      class="text-button"
                      :disabled="busy"
                      @click="trackAction(t.id, 'delete')"
                    >
                      删除</button
                    ><RouterLink :to="`/tracks/${t.id}`">评论管理</RouterLink>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div></ResourceState
      >
      <p class="subtle-note">
        点击评论管理可查看并删除违规评论；歌单详情页支持删除违规歌单，但不能编辑他人歌单
      </p>
    </section>
    <section v-else-if="section === 'catalog'" class="panel">
      <div class="section-heading">
        <h2>基础资料</h2>
        <button class="button primary" :disabled="busy" @click="open()">新增资料</button>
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
        <input
          v-model="catalogQuery"
          type="search"
          class="compact-search catalog-search"
          aria-label="检索资料名称或编号"
          maxlength="100"
          placeholder="搜索名称或编号…"
        />
      </div>
      <div class="admin-table-wrap">
        <table class="admin-table">
          <thead>
            <tr>
              <th>编号</th>
              <th>名称</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in filteredCatalog" :key="item.id">
              <td>{{ item.id }}</td>
              <td>{{ item.name }}</td>
              <td>
                <div class="button-row">
                  <button class="text-button" :disabled="busy" @click="open(item)">编辑</button
                  ><button class="text-button" :disabled="busy" @click="removeCatalog(item.id)">
                    删除
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <h3>专辑歌手关联</h3>
      <div class="relation-controls">
        <div class="relation-picker">
          <input
            v-model="relationAlbumQuery"
            type="search"
            class="compact-search"
            aria-label="筛选关联专辑"
            maxlength="100"
            placeholder="筛选专辑…"
          /><label class="field"
            >专辑<select v-model="relationAlbum">
              <option :value="undefined">请选择</option>
              <option v-for="a in filteredRelationAlbums" :key="a.id" :value="a.id">
                {{ a.name }}
              </option>
            </select></label
          >
        </div>
        <div class="relation-picker">
          <input
            v-model="relationArtistQuery"
            type="search"
            class="compact-search"
            aria-label="筛选关联歌手"
            maxlength="100"
            placeholder="筛选歌手…"
          /><label class="field"
            >歌手<select v-model="relationArtist">
              <option :value="undefined">请选择</option>
              <option v-for="a in filteredRelationArtists" :key="a.id" :value="a.id">
                {{ a.name }}
              </option>
            </select></label
          >
        </div>
        <div class="button-row">
          <button
            class="button secondary"
            :disabled="busy || !relationAlbum || !relationArtist"
            @click="relation('PUT')"
          >
            建立关联</button
          ><button
            class="button secondary"
            :disabled="busy || !relationAlbum || !relationArtist"
            @click="relation('DELETE')"
          >
            解除关联
          </button>
        </div>
      </div>
      <p v-if="relationAlbum" class="muted">
        已关联：{{
          resource.data.value?.catalog.artists
            .filter((a) =>
              resource.data.value?.catalog.albums
                .find((x) => x.id === relationAlbum)
                ?.artistIds.includes(a.id),
            )
            .map((a) => a.name)
            .join('、') || '无'
        }}
      </p>
    </section>
    <section v-else-if="section === 'users'" class="panel">
      <h2>用户权限</h2>
      <p class="notice">仅支持授予管理员角色，暂不支持降权（列表包含现存全部用户，重复授予无副作用）</p>
      <form v-server-errors="serverError" class="grant-form" @submit.prevent="grant">
        <label class="field"
          >检索用户<input
            v-model="userQuery"
            type="search"
            maxlength="50"
            placeholder="输入用户名 / 昵称或编号筛选…"
        /></label>
        <div class="button-row">
          <label class="field"
            >选择用户<select v-model="grantId" name="role" required>
              <option :value="undefined">请选择（匹配 {{ filteredUsers.length }} 人）</option>
              <option v-for="u in filteredUsers" :key="u.id!" :value="u.id!">
                {{ u.name }}（{{ u.id }}）
              </option>
            </select></label
          ><button class="button primary" :disabled="busy || !grantId">授予管理员</button>
        </div>
      </form>
    </section>
    <section v-else>
      <div class="stat-grid">
        <div class="stat-card">
          <span>音乐总数</span><strong>{{ resource.data.value?.tracks.length || 0 }}</strong>
        </div>
        <div class="stat-card">
          <span>现存用户</span><strong>{{ resource.data.value?.users.length || 0 }}</strong>
        </div>
        <div class="stat-card">
          <span>音乐标签</span><strong>{{ resource.data.value?.catalog.tags.length || 0 }}</strong>
        </div>
      </div>
      <ResourceState :loading="library.loading.value" :error="library.error.value" @retry="library.load">
        <div v-if="library.data.value" class="listening-grid library-stats">
          <section class="panel">
            <h2>曲库审核状态</h2>
            <dl class="library-metrics">
              <div v-for="(label, key) in statusNames" :key="key">
                <dt>{{ label }}</dt><dd>{{ library.data.value.counts[key] }}</dd>
              </div>
            </dl>
            <h3>待审时长</h3>
            <dl class="library-metrics">
              <div><dt>少于 1 天</dt><dd>{{ library.data.value.pending.under_day }}</dd></div>
              <div><dt>1 至 6 天</dt><dd>{{ library.data.value.pending.under_week }}</dd></div>
              <div><dt>7 天及以上</dt><dd>{{ library.data.value.pending.older }}</dd></div>
            </dl>
          </section>
          <section class="panel">
            <h2>每月上传量</h2>
            <p v-if="!library.data.value.monthly.length" class="muted">暂无上传记录</p>
            <dl v-else class="library-metrics">
              <div v-for="row in library.data.value.monthly" :key="row.month">
                <dt>{{ row.month }}</dt><dd>{{ row.count }} 首</dd>
              </div>
            </dl>
          </section>
        </div>
      </ResourceState>
      <ResourceState :loading="stats.loading.value" :error="stats.error.value" @retry="stats.load"
        ><section class="panel">
          <h2>按标签统计</h2>
          <p class="muted">
            包含所有审核状态；同一音乐可能属于多个标签，标签总数不能直接相加作为系统总数
          </p>
          <div class="admin-table-wrap">
            <table class="admin-table">
              <thead>
                <tr>
                  <th>标签</th>
                  <th v-for="label in statusNames" :key="label">{{ label }}</th>
                  <th>总数</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in stats.data.value?.tags" :key="row.tag.id">
                  <td>{{ row.tag.name }}</td>
                  <td v-for="(_, key) in statusNames" :key="key">{{ row.counts[key] }}</td>
                  <td>{{ row.counts.total }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <h2>按用户上传统计</h2>
          <div class="admin-table-wrap">
            <table class="admin-table">
              <thead>
                <tr>
                  <th>用户</th>
                  <th v-for="label in statusNames" :key="label">{{ label }}</th>
                  <th>总数</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in stats.data.value?.uploads.items" :key="row.user.id!">
                  <td>{{ row.user.display_name }}</td>
                  <td v-for="(_, key) in statusNames" :key="key">{{ row.counts[key] }}</td>
                  <td>{{ row.counts.total }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="button-row">
            <button class="button secondary" :disabled="page <= 1" @click="page--">上一页</button
            ><span
              >第 {{ page }} /
              {{ Math.max(1, stats.data.value?.uploads.pagination.total_pages || 1) }} 页</span
            ><button
              class="button secondary"
              :disabled="
                !stats.data.value || page >= stats.data.value.uploads.pagination.total_pages
              "
              @click="page++"
            >
              下一页
            </button>
          </div>
          <h2>注销用户遗留音乐</h2>
          <p v-for="(label, key) in statusNames" :key="key">
            {{ label }}：{{ stats.data.value?.deleted[key] || 0 }}
          </p>
          <p>总数：{{ stats.data.value?.deleted.total || 0 }}</p>
        </section></ResourceState
      >
    </section>
  </ResourceState>
  <AppDialog
    :open="editing"
    :title="editId ? '编辑资料' : '新增资料'"
    @close="!busy && (editing = false)"
    ><form v-server-errors="dialogServerError" @submit.prevent="save">
      <label class="field"
        >名称<input
          v-model="form.name"
          name="name"
          required
          :maxlength="catalogTab === 'tags' ? 50 : 100" /></label
      ><label v-if="catalogTab === 'tags'" class="field"
        >说明<textarea v-model="form.description" name="description" maxlength="255" /></label
      ><label v-else class="field"
        >简介<textarea v-model="form.bio" name="bio" maxlength="2000" /></label
      ><label v-if="catalogTab === 'albums'" class="field"
        >发行日期<input v-model="form.release_date" name="release_date" type="date"
      /></label>
      <p v-if="dialogError" class="form-error" role="alert">{{ dialogError }}</p>
      <button class="button primary" :disabled="busy">保存资料</button>
    </form></AppDialog
  >
  <AppDialog
    :open="reviewId !== undefined"
    title="审核音乐"
    @close="!busy && (reviewId = undefined)"
    ><form v-server-errors="dialogServerError" @submit.prevent="review">
      <label class="field"
        >审核结果<select v-model="reviewStatus" name="status">
          <option value="approved">通过</option>
          <option value="rejected">拒绝</option>
        </select></label
      ><label class="field"
        >审核意见<textarea v-model="reviewComment" name="comment" maxlength="2000" />
      </label>
      <p v-if="dialogError" class="form-error" role="alert">{{ dialogError }}</p>
      <button class="button primary" :disabled="busy">提交审核结果</button>
    </form></AppDialog
  >
</template>
