import { defineStore } from 'pinia'

export const useUserStore = defineStore('user', {
  state: () => ({ profile: null, permissions: [] }),
  actions: {
    setProfile(profile) {
      this.profile = profile
      this.permissions = profile?.permissions || []
    },
    clearProfile() {
      this.profile = null
      this.permissions = []
    },
  },
})
