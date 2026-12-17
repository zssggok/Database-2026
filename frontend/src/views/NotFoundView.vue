<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
const route = useRoute(),
  forbidden = computed(() => route.path === '/forbidden')
</script>
<template>
  <section class="not-found">
    <AppIcon :name="forbidden ? 'LockKeyhole' : 'Headphones'" :size="55" />
    <p class="eyebrow">{{ forbidden ? '403 / ACCESS' : '404 / NOT FOUND' }}</p>
    <h1>{{ forbidden ? '无权访问此页面' : '页面不存在' }}</h1>
    <p class="muted">
      {{
        forbidden
          ? '当前页面需要管理员权限'
          : '请检查访问路径，或返回首页继续浏览'
      }}
    </p>
    <RouterLink to="/" class="button primary">返回发现音乐</RouterLink>
  </section>
</template>
