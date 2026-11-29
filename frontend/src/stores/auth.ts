import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../api'
import type { User } from '../types'
export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const ready = ref(false)
  async function restore() {
    try {
      user.value = await api.getMe()
    } finally {
      ready.value = true
    }
  }
  async function login(name: string, password: string) {
    user.value = await api.login(name, password)
  }
  async function logout() {
    await api.logout()
    user.value = null
  }
  return { user, ready, restore, login, logout }
})
