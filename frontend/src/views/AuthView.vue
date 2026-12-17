<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { vServerErrors } from '../composables/serverErrors'
import { api, isMock, privateSite } from '../api'
import { useAuthStore } from '../stores/auth'
import { useUiStore } from '../stores/ui'
import { errorMessage } from '../lib/format'
import HeroArt from '../components/HeroArt.vue'
import AppIcon from '../components/AppIcon.vue'
const serverError = ref<unknown>(null)
const route = useRoute(),
  router = useRouter(),
  auth = useAuthStore(),
  ui = useUiStore(),
  register = computed(() => route.path === '/register'),
  busy = ref(false),
  error = ref('')
const form = reactive({ username: '', password: '', confirm: '', email: '', nickname: '' })
watch(
  () => route.path,
  () => {
    error.value = ''
    serverError.value = null
    form.password = ''
    form.confirm = ''
    form.username = String(route.query.registered || '')
  },
  { immediate: true },
)
function destination() {
  const next = String(route.query.next || '/')
  return next.startsWith('/') && !next.startsWith('//') && !/^\/(login|register)/.test(next)
    ? next
    : '/'
}
async function submit() {
  if (busy.value) return
  error.value = ''
  serverError.value = null
  if (register.value && form.password !== form.confirm) {
    error.value = '两次输入的密码不一致'
    return
  }
  busy.value = true
  try {
    if (register.value) {
      await api.register(form)
      ui.notify('注册成功，请登录新账号')
      await router.push({ path: '/login', query: { registered: form.username } })
    } else {
      await auth.login(form.username, form.password)
      ui.changed()
      ui.notify(`欢迎回来，${auth.user?.nickname || auth.user?.username}`)
      await router.push(destination())
    }
  } catch (e) {
    serverError.value = e
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function demo(username: string) {
  form.username = username
  form.password = 'demo1234'
  await submit()
}
</script>
<template>
  <section class="auth-layout">
    <div class="auth-story">
      <p class="eyebrow">SHIYIN MUSIC</p>
      <h1>拾音音乐与<br />歌单平台</h1>
      <p>上传与检索音频、整理个人歌单，<br />在曲目下交流评论</p>
      <HeroArt /><span>{{ privateSite ? '登录后浏览曲库和试听' : '支持游客试听、个人空间与内容审核管理' }}</span>
    </div>
    <div class="auth-card">
      <span class="auth-symbol"><AppIcon name="AudioLines" :size="25" /></span>
      <h2>{{ register ? '注册账号' : '登录拾音' }}</h2>
      <p class="muted">
        {{ register ? '创建账号以使用上传、歌单和评论功能' : '输入用户名和密码登录' }}
      </p>
      <form v-server-errors="serverError" @submit.prevent="submit">
        <label class="field"
          >用户名<input
            v-model="form.username"
            name="username"
            autocomplete="username"
            required
            maxlength="7"
            placeholder="最多 7 个字符" /></label
        ><label v-if="register" class="field"
          >邮箱<input
            v-model="form.email"
            name="email"
            type="email"
            autocomplete="email"
            required
            maxlength="50"
            placeholder="输入常用邮箱" /></label
        ><label v-if="register" class="field"
          >昵称 <span class="optional">可选</span
          ><input
            v-model="form.nickname"
            name="nickname"
            autocomplete="nickname"
            maxlength="50"
            placeholder="用于页面展示的名称" /></label
        ><label class="field"
          >密码<input
            v-model="form.password"
            name="password"
            type="password"
            :autocomplete="register ? 'new-password' : 'current-password'"
            required
            minlength="8"
            maxlength="128"
            placeholder="8–128 个字符" /></label
        ><label v-if="register" class="field"
          >确认密码<input
            v-model="form.confirm"
            type="password"
            autocomplete="new-password"
            required
            minlength="8"
            maxlength="128"
            placeholder="再输入一次密码"
        /></label>
        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        <button class="button primary full-width" :disabled="busy">
          {{ busy ? '请稍候…' : register ? '注册账号' : '登录' }}
        </button>
      </form>
      <p v-if="!privateSite" class="auth-switch">
        {{ register ? '已有账号？' : '还没有账号？' }}
        <RouterLink
          :to="{
            path: register ? '/login' : '/register',
            query: route.query.next ? { next: route.query.next } : {},
          }"
          >{{ register ? '去登录' : '立即注册' }}</RouterLink
        >
      </p>
      <div v-if="isMock && !register" class="demo-accounts">
        <p>演示账号快捷登录</p>
        <div>
          <button class="button secondary" :disabled="busy" @click="demo('linjian')">
            <AppIcon name="Headphones" :size="17" />普通用户演示</button
          ><button class="button secondary" :disabled="busy" @click="demo('admin')">
            <AppIcon name="ShieldCheck" :size="17" />管理员演示
          </button>
        </div>
        <small>演示账号 linjian / admin，密码 demo1234（请勿输入真实密码）</small>
      </div>
    </div>
  </section>
</template>
