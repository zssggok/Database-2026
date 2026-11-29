<script setup lang="ts">
import AppIcon from './AppIcon.vue'
defineProps<{ loading?: boolean; error?: string; empty?: boolean; message?: string }>()
defineEmits<{ retry: [] }>()
</script>
<template>
  <div v-if="loading" class="resource-state" role="status">
    <AppIcon class="spin" name="LoaderCircle" :size="25" />
    <p>正在拾起好声音…</p>
  </div>
  <div v-else-if="error" class="resource-state" role="alert">
    <AppIcon name="Headphones" :size="32" />
    <h3>暂时没能加载</h3>
    <p>{{ error }}</p>
    <button class="button secondary" @click="$emit('retry')">重新加载</button>
  </div>
  <div v-else-if="empty" class="resource-state">
    <AppIcon name="FolderMusic" :size="35" />
    <h3>{{ message || '这里还没有内容' }}</h3>
    <p>下一段喜欢的旋律，也许就在发现页。</p>
    <slot />
  </div>
  <slot v-else />
</template>
