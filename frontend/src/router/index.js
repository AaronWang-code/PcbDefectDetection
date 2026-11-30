import { createRouter, createWebHistory } from 'vue-router'
import LoginPage from '../views/LoginPage.vue'
import RegisterPage from '../views/RegisterPage.vue'
import ShellPage from '../views/ShellPage.vue'
import { useUserStore } from '../stores/user'

const pages = [
  'chat',
  'detection',
  'inspection-tasks/:id?',
  'defects/:id?',
  'models',
  'datasets',
  'dashboard',
  'history',
  'profile',
  'admin/users',
  'admin/roles',
]

const routes = [
  { path: '/', redirect: '/dashboard' },
  { path: '/login', component: LoginPage },
  { path: '/register', component: RegisterPage },
  ...pages.map(path => ({ path: '/' + path, component: ShellPage, props: route => ({ title: route.path }) })),
  { path: '/:pathMatch(.*)*', component: ShellPage, props: { title: '404' } },
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach(async to => {
  if (to.path === '/login' || to.path === '/register') return true

  try {
    const response = await fetch('/api/v1/auth/me', { credentials: 'include' })
    if (!response.ok) throw new Error('登录已过期')
    const payload = await response.json()
    useUserStore().setProfile(payload.data)
    return true
  } catch {
    useUserStore().clearProfile()
    return { path: '/login', query: { redirect: to.fullPath } }
  }
})

export default router
