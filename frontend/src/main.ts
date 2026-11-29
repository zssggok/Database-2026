import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { router } from './router'
import { useAuthStore } from './stores/auth'
import { useUiStore } from './stores/ui'
import './styles.css'
async function bootstrap() {
  const app = createApp(App)
  app.use(createPinia())
  const auth = useAuthStore()
  try {
    await auth.restore()
  } catch {
    useUiStore().notify('暂时无法恢复登录信息，可以稍后重试', 'error')
  }
  app.use(router)
  await router.isReady()
  app.mount('#app')
  window.addEventListener('shiyin:auth-required', () => {
    auth.user = null
    if (router.currentRoute.value.meta.auth)
      void router.replace({ path: '/login', query: { next: router.currentRoute.value.fullPath } })
  })
}
void bootstrap()
