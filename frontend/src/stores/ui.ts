import { defineStore } from 'pinia'
import { ref } from 'vue'
export type ThemeMode = 'glass' | 'editorial'
const THEME_KEY = 'shiyin.theme.v1'
function readTheme(): ThemeMode {
  try {
    return window.localStorage.getItem(THEME_KEY) === 'editorial' ? 'editorial' : 'glass'
  } catch {
    return 'glass'
  }
}
export const useUiStore = defineStore('ui', () => {
  const revision = ref(0),
    mobileMenu = ref(false),
    createPlaylistOpen = ref(false),
    trackToAdd = ref<number | null>(null),
    theme = ref<ThemeMode>(readTheme())
  function applyTheme(mode: ThemeMode) {
    theme.value = mode
    document.documentElement.dataset.theme = mode
    try {
      window.localStorage.setItem(THEME_KEY, mode)
    } catch {
      /* ignore storage restrictions */
    }
  }
  function toggleTheme() {
    applyTheme(theme.value === 'glass' ? 'editorial' : 'glass')
  }
  applyTheme(theme.value)
  const toasts = ref<{ id: number; text: string; kind: 'success' | 'error' | 'info' }[]>([])
  const confirmation = ref<{ title: string; message: string } | null>(null)
  let finish: ((value: boolean) => void) | null = null
  function notify(text: string, kind: 'success' | 'error' | 'info' = 'success') {
    const id = Date.now() + Math.random()
    toasts.value.push({ id, text, kind })
    setTimeout(() => {
      toasts.value = toasts.value.filter((t) => t.id !== id)
    }, 4500)
  }
  function confirm(title: string, message: string) {
    confirmation.value = { title, message }
    return new Promise<boolean>((resolve) => {
      finish = resolve
    })
  }
  function resolveConfirm(value: boolean) {
    confirmation.value = null
    finish?.(value)
    finish = null
  }
  return {
    revision,
    mobileMenu,
    createPlaylistOpen,
    trackToAdd,
    theme,
    applyTheme,
    toggleTheme,
    toasts,
    confirmation,
    notify,
    confirm,
    resolveConfirm,
    changed: () => {
      revision.value++
    },
  }
})
