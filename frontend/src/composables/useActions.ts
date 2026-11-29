import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useUiStore } from '../stores/ui'
import { errorMessage } from '../lib/format'
export function useActions() {
  const router = useRouter(),
    route = useRoute(),
    auth = useAuthStore(),
    ui = useUiStore()
  function requireAuth() {
    if (auth.user) return true
    ui.notify('登录后就可以继续操作了', 'info')
    void router.push({ path: '/login', query: { next: route.fullPath } })
    return false
  }
  async function perform(action: () => Promise<unknown>, message?: string) {
    try {
      await action()
      if (message) ui.notify(message)
      ui.changed()
      return true
    } catch (e) {
      ui.notify(errorMessage(e), 'error')
      return false
    }
  }
  return { requireAuth, perform }
}
