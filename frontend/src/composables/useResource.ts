import { shallowRef, ref, watch, type WatchSource } from 'vue'
import { useAuthStore } from '../stores/auth'
import { useUiStore } from '../stores/ui'
import { errorMessage } from '../lib/format'
export function useResource<T>(loader: () => Promise<T>, deps: WatchSource[] = []) {
  const data = shallowRef<T | null>(null),
    loading = ref(true),
    error = ref('')
  let generation = 0
  const auth = useAuthStore(),
    ui = useUiStore()
  async function load() {
    const current = ++generation
    loading.value = true
    error.value = ''
    try {
      const value = await loader()
      if (current === generation) data.value = value
    } catch (e) {
      if (current === generation) error.value = errorMessage(e)
    } finally {
      if (current === generation) loading.value = false
    }
  }
  watch([...deps, () => auth.user?.id, () => ui.revision], () => void load(), { immediate: true })
  return { data, loading, error, load }
}
