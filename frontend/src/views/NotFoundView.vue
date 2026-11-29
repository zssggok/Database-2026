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
    <p class="eyebrow">{{ forbidden ? '403 / ACCESS' : '404 / SILENCE' }}</p>
    <h1>{{ forbidden ? '这段声音，暂未向你开放' : '好像走进了一段留白' }}</h1>
    <p class="muted">
      {{
        forbidden
          ? '这个页面需要管理员身份，你仍可以继续发现音乐。'
          : '这个页面没有找到，换个方向继续听听吧。'
      }}
    </p>
    <RouterLink to="/" class="button primary">返回发现音乐</RouterLink>
  </section>
</template>
