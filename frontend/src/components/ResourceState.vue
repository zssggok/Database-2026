<script setup lang="ts">
import AppIcon from './AppIcon.vue'
defineProps<{
  loading?: boolean
  error?: string
  empty?: boolean
  message?: string
  hint?: string
}>()
defineEmits<{ retry: [] }>()
</script>
<template>
  <div v-if="loading" class="resource-state" role="status">
    <AppIcon class="spin" name="LoaderCircle" :size="25" />
    <p>加载中…</p>
  </div>
  <div v-else-if="error" class="resource-state" role="alert">
    <AppIcon name="Headphones" :size="32" />
    <h3>加载失败</h3>
    <p>{{ error }}</p>
    <button class="button secondary" @click="$emit('retry')">重新加载</button>
  </div>
  <div v-else-if="empty" class="resource-state">
    <AppIcon name="FolderMusic" :size="35" />
    <h3>{{ message || '暂无内容' }}</h3>
    <p v-if="hint">{{ hint }}</p>
    <slot name="empty-action" />
  </div>
  <slot v-else />
</template>
