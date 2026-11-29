<script setup lang="ts">
import { ref, watch, onMounted } from 'vue'
import AppIcon from './AppIcon.vue'
const props = defineProps<{ open: boolean; title: string }>()
const emit = defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement>()
function sync() {
  if (props.open && !dialog.value?.open) dialog.value?.showModal()
  else if (!props.open && dialog.value?.open) dialog.value.close()
}
watch(() => props.open, sync)
onMounted(sync)
</script>
<template>
  <dialog
    ref="dialog"
    class="dialog"
    :aria-label="title"
    @cancel.prevent="emit('close')"
    @click="$event.target === dialog && emit('close')"
  >
    <header class="dialog-heading">
      <h2>{{ title }}</h2>
      <button class="icon-button" type="button" aria-label="关闭弹窗" @click="emit('close')">
        <AppIcon name="X" />
      </button>
    </header>
    <slot />
  </dialog>
</template>
