<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  Aim,
  ArrowDown,
  ChatDotRound,
  Clock,
  Cpu,
  DataAnalysis,
  Files,
  Menu,
  SwitchButton,
  User,
} from '@element-plus/icons-vue'
import { useRoute, useRouter } from 'vue-router'
import { logout } from '../api/auth'
import { useUserStore } from '../stores/user'
import ChatPage from './ChatPage.vue'
import DashboardPage from './DashboardPage.vue'
import DetectionPage from './DetectionPage.vue'
import HistoryPage from './HistoryPage.vue'
import ModelPage from './ModelPage.vue'
import DatasetPage from './DatasetPage.vue'
import ProfilePage from './ProfilePage.vue'

defineProps({ title: { type: String, required: true } })

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const userMenuOpen = ref(false)
const mobileNavOpen = ref(false)
const isLoggingOut = ref(false)
const userMenuRoot = ref(null)

const backgroundVariant = computed(() => {
  const path = route.path

    if (path === '/dashboard') return 'background2'
  if (path === '/chat' || path === '/models' || path === '/history') return 'background2'
  if (
    path === '/detection' ||
    path.startsWith('/inspection-tasks') ||
    path.startsWith('/defects') ||
    path === '/datasets' ||
    path === '/profile'
  ) {
    return 'background3'
  }

  return ''
})
const shellClasses = computed(() => (
  [
    ...(backgroundVariant.value
      ? ['app-shell--image', `app-shell--${backgroundVariant.value}`]
      : []),
      ...(route.path === '/chat' ? ['app-shell--chat'] : []),
      ...(route.path === '/dashboard' ? ['app-shell--dashboard'] : []),
      ...(route.path === '/detection' ? ['app-shell--detection'] : []),
    ...(route.path === '/history' ? ['app-shell--history'] : []),
    ...(route.path === '/models' ? ['app-shell--models'] : []),
    ...(route.path === '/datasets' ? ['app-shell--datasets'] : []),
    ...(route.path === '/profile' ? ['app-shell--profile'] : []),
  ]
))

const navItems = [
  { path: '/dashboard', label: '\u6570\u636e\u603b\u89c8', icon: DataAnalysis },
  { path: '/chat', label: '\u667a\u80fd\u52a9\u624b', icon: ChatDotRound },
  { path: '/detection', label: '\u68c0\u6d4b\u4e2d\u5fc3', icon: Aim },
  { path: '/models', label: '\u6a21\u578b', icon: Cpu },
  { path: '/datasets', label: '\u6570\u636e\u96c6', icon: Files },
  { path: '/history', label: '\u5386\u53f2\u8bb0\u5f55', icon: Clock },
]

const pageTitles = {
  '/profile': '\u4e2a\u4eba\u8d44\u6599',
  '/inspection-tasks': '\u68c0\u6d4b\u4efb\u52a1',
  '/defects': '\u7f3a\u9677\u8be6\u60c5',
}

const currentNavItem = computed(() => navItems.find(item => isNavActive(item)) || navItems[0])
const currentPageIcon = computed(() => currentNavItem.value?.icon || User)
const pageTitle = computed(() => {
  const matchedTitle = Object.entries(pageTitles).find(([path]) => route.path.startsWith(path))
  return matchedTitle?.[1] || currentNavItem.value?.label || '\u5de5\u4f5c\u53f0'
})
const displayName = computed(() => userStore.profile?.username || '\u5f53\u524d\u7528\u6237')
const displayEmail = computed(() => userStore.profile?.email || '\u672a\u8bfb\u53d6\u8d26\u53f7\u4fe1\u606f')
const avatarUrl = computed(() => userStore.profile?.avatar_url || '')
const avatarInitial = computed(() => displayName.value.trim().charAt(0).toUpperCase() || 'P')

function isNavActive(item) {
  if (item.path === '/detection') {
    return (
      route.path === '/detection' ||
      route.path.startsWith('/inspection-tasks') ||
      route.path.startsWith('/defects')
    )
  }

  return route.path === item.path || route.path.startsWith(item.path + '/')
}

function closeMenus() {
  mobileNavOpen.value = false
  userMenuOpen.value = false
}

function handleDocumentClick(event) {
  if (userMenuRoot.value && !userMenuRoot.value.contains(event.target)) {
    userMenuOpen.value = false
  }
}

function handleKeydown(event) {
  if (event.key === 'Escape') {
    closeMenus()
  }
}

async function handleLogout() {
  if (isLoggingOut.value) return

  isLoggingOut.value = true
  userMenuOpen.value = false

  try {
    await logout()
  } catch {
    // The local session is still cleared when the server is unavailable.
  } finally {
    userStore.clearProfile()
    isLoggingOut.value = false
    await router.push('/login')
  }
}

onMounted(() => {
  document.addEventListener('click', handleDocumentClick)
  document.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('click', handleDocumentClick)
  document.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <div class="app-shell" :class="shellClasses">
    <header class="topbar">
      <div class="topbar-inner">
        <router-link class="brand-lockup" to="/dashboard" aria-label="PCBGuard" @click="closeMenus">
          <img src="/assets/pcbguard-icon.svg" alt="" class="brand-icon" />
          <span>PCBGuard</span>
        </router-link>

        <button
          type="button"
          class="nav-toggle"
          :aria-expanded="mobileNavOpen"
          aria-controls="primary-navigation"
          aria-label="&#x6253;&#x5F00;&#x5BFC;&#x822A;&#x83DC;&#x5355;"
          @click.stop="mobileNavOpen = !mobileNavOpen"
        >
          <el-icon class="menu-icon" :size="15" aria-hidden="true"><Menu /></el-icon>
        </button>

        <nav
          id="primary-navigation"
          class="main-nav"
          :class="{ 'is-open': mobileNavOpen }"
          aria-label="&#x4E3B;&#x5BFC;&#x822A;"
        >
          <router-link
            v-for="item in navItems"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ 'is-active': isNavActive(item) }"
            :aria-current="isNavActive(item) ? 'page' : undefined"
            @click="mobileNavOpen = false"
          >
            <el-icon class="nav-item__icon" :size="16" aria-hidden="true">
              <component :is="item.icon" />
            </el-icon>
            <span>{{ item.label }}</span>
          </router-link>
        </nav>

        <div ref="userMenuRoot" class="user-area">
          <button
            type="button"
            class="user-trigger"
            :aria-expanded="userMenuOpen"
            aria-haspopup="menu"
            @click.stop="userMenuOpen = !userMenuOpen"
          >
            <span class="avatar" aria-hidden="true">
              <img v-if="avatarUrl" :src="avatarUrl" alt="" />
              <span v-else>{{ avatarInitial }}</span>
            </span>
            <span class="user-summary">
              <strong>{{ displayName }}</strong>
              <small>{{ displayEmail }}</small>
            </span>
            <el-icon class="user-trigger__arrow" :size="15" aria-hidden="true"><ArrowDown /></el-icon>
          </button>

          <div v-if="userMenuOpen" class="user-menu" role="menu">
            <div class="user-menu__identity">
              <span class="avatar avatar--large" aria-hidden="true">
                <img v-if="avatarUrl" :src="avatarUrl" alt="" />
                <span v-else>{{ avatarInitial }}</span>
              </span>
              <div>
                <strong>{{ displayName }}</strong>
                <small>{{ displayEmail }}</small>
              </div>
            </div>

            <router-link class="user-menu__item" to="/profile" role="menuitem" @click="userMenuOpen = false">
              <el-icon class="user-menu__icon" :size="17" aria-hidden="true"><User /></el-icon>
              <span>&#x4E2A;&#x4EBA;&#x8D44;&#x6599;</span>
            </router-link>
            <button
              type="button"
              class="user-menu__item user-menu__item--button"
              role="menuitem"
              :disabled="isLoggingOut"
              @click="handleLogout"
            >
              <el-icon class="user-menu__icon" :size="17" aria-hidden="true"><SwitchButton /></el-icon>
              <span>{{ isLoggingOut ? '\u6B63\u5728\u9000\u51FA\u2026' : '\u9000\u51FA\u767B\u5F55' }}</span>
            </button>
          </div>
        </div>
      </div>
    </header>

    <main class="main-content" :class="{ 'main-content--chat': route.path === '/chat', 'main-content--dashboard': route.path === '/dashboard', 'main-content--detection': route.path === '/detection', 'main-content--history': route.path === '/history', 'main-content--models': route.path === '/models', 'main-content--datasets': route.path === '/datasets', 'main-content--profile': route.path === '/profile' }">
      <div class="content-inner" :class="{ 'content-inner--chat': route.path === '/chat', 'content-inner--dashboard': route.path === '/dashboard', 'content-inner--detection': route.path === '/detection', 'content-inner--history': route.path === '/history', 'content-inner--models': route.path === '/models', 'content-inner--datasets': route.path === '/datasets', 'content-inner--profile': route.path === '/profile' }">
          <div v-if="!['/dashboard', '/chat', '/detection', '/history', '/models', '/datasets', '/profile'].includes(route.path)" class="page-intro">
          <h1>{{ pageTitle }}</h1>
        </div>

        <ChatPage v-if="route.path === '/chat'" />

        <DashboardPage v-else-if="route.path === '/dashboard'" />

        <DetectionPage v-else-if="route.path === '/detection'" />

        <HistoryPage v-else-if="route.path === '/history'" />

        <ModelPage v-else-if="route.path === '/models'" />

        <DatasetPage v-else-if="route.path === '/datasets'" />

        <ProfilePage v-else-if="route.path === '/profile'" />

        <section v-else class="workspace-frame" :aria-label="pageTitle">
          <div class="workspace-frame__icon">
            <el-icon class="workspace-icon" :size="25" aria-hidden="true">
              <component :is="currentPageIcon" />
            </el-icon>
          </div>
          <div>
            <h2>{{ pageTitle }}</h2>
            <p>{{ route.path }}</p>
          </div>
        </section>
      </div>
    </main>
  </div>
</template>

<style scoped>
:global(*) {
  box-sizing: border-box;
}

:global(body) {
  margin: 0;
  min-width: 320px;
  overflow-x: hidden;
  background: #f5f4ed;
  color: #141413;
  font-family: Arial, system-ui, sans-serif;
}

:global(button),
:global(input) {
  font: inherit;
}

.app-shell {
  position: relative;
  isolation: isolate;
  min-height: 100svh;
  background: #f5f4ed;
}

.app-shell--image::before,
.app-shell--image::after {
  position: absolute;
  inset: 0;
  pointer-events: none;
  content: '';
}

.app-shell--image::before {
  z-index: -2;
  inset: -18px;
  background-position: center;
  background-repeat: no-repeat;
  background-size: cover;
  filter: blur(8px);
  opacity: 0.28;
  transform: scale(1.03);
}

.app-shell--background1::before {
  background-image: url('/assets/background1.jpg');
  background-position: center 30%;
}

.app-shell--background2::before {
  background-image: url('/assets/background2.png');
  background-position: center;
}

.app-shell--background3::before {
  background-image: url('/assets/background3.png');
  background-position: center 28%;
}

.app-shell--image::after {
  z-index: -1;
  background: rgba(245, 244, 237, 0.48);
}

.app-shell--chat::after {
  z-index: -1;
  background: rgba(229, 218, 247, 0.2);
  backdrop-filter: blur(2px);
}

.app-shell--detection::after {
  z-index: -1;
  background: rgba(6, 7, 31, 0.22);
  backdrop-filter: blur(2px);
}

  .app-shell--chat,
  .app-shell--dashboard,
  .app-shell--detection,
  .app-shell--models,
  .app-shell--datasets,
  .app-shell--profile {
    height: 100dvh;
    min-height: 100dvh;
    overflow: hidden;
  }

.app-shell--history::after {
  z-index: -1;
  background: rgba(229, 218, 247, 0.2);
  backdrop-filter: blur(2px);
}

.app-shell--history {
  height: 100dvh;
  min-height: 100dvh;
  overflow: hidden;
}

.app-shell--models::after {
  z-index: -1;
  background: rgba(229, 218, 247, 0.2);
  backdrop-filter: blur(2px);
}

.app-shell--datasets::after {
  z-index: -1;
  background: rgba(6, 7, 31, 0.22);
  backdrop-filter: blur(2px);
}

.app-shell--profile::after {
  z-index: -1;
  background: rgba(6, 7, 31, 0.22);
  backdrop-filter: blur(2px);
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  height: 68px;
  border-bottom: 1px solid #f0eee6;
  background: #faf9f5;
}

.topbar-inner {
  position: relative;
  display: flex;
  align-items: center;
  width: 100%;
  height: 100%;
  margin: 0 auto;
  padding-inline: clamp(24px, 3vw, 64px);
}

.brand-lockup {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 10px;
  color: #141413;
  font-size: 18px;
  font-weight: 700;
  text-decoration: none;
}

.brand-icon {
  width: 38px;
  height: 38px;
  padding: 4px;
  border-radius: 11px;
  background: #e7fbf7;
}

.main-nav {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  flex: 1;
  min-width: 0;
  margin: 0 30px;
}

.nav-item {
  display: inline-flex;
  flex: 1 1 0;
  align-items: center;
  gap: 7px;
  min-height: 40px;
  min-width: 0;
  padding: 0 12px;
  border-radius: 10px;
  color: #5e5d59;
  font-size: 14px;
  font-weight: 600;
  text-decoration: none;
  justify-content: center;
  white-space: nowrap;
  transition: background 160ms ease, color 160ms ease;
}

.nav-item__icon,
.menu-icon,
.user-trigger__arrow,
.user-menu__icon,
.workspace-icon {
  display: inline-flex;
  flex: 0 0 auto;
  line-height: 1;
}

.nav-item:hover {
  color: #141413;
  background: #f0eee6;
}

.nav-item.is-active {
  color: #0d6b65;
  background: #e7fbf7;
}

.user-area {
  position: relative;
  flex: 0 0 auto;
}

.user-trigger {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  min-height: 46px;
  padding: 3px 5px 3px 4px;
  border: 1px solid transparent;
  border-radius: 13px;
  background: transparent;
  color: #141413;
  cursor: pointer;
  text-align: left;
}

.user-trigger:hover,
.user-trigger:focus-visible {
  border-color: #e8e6dc;
  background: #f5f4ed;
  outline: none;
}

.avatar {
  display: inline-grid;
  flex: 0 0 auto;
  place-items: center;
  width: 36px;
  height: 36px;
  overflow: hidden;
  border-radius: 50%;
  background: #0d6b65;
  color: #faf9f5;
  font-size: 14px;
  font-weight: 700;
}

.avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar--large {
  width: 42px;
  height: 42px;
}

.user-summary {
  display: grid;
  gap: 2px;
  min-width: 112px;
}

.user-summary strong,
.user-menu__identity strong {
  overflow: hidden;
  color: #141413;
  font-size: 13px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-summary small,
.user-menu__identity small {
  overflow: hidden;
  color: #87867f;
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-trigger__arrow {
  color: #87867f;
}

.user-menu {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  width: 264px;
  padding: 8px;
  border: 1px solid #f0eee6;
  border-radius: 14px;
  background: #faf9f5;
  box-shadow: rgba(0, 0, 0, 0.08) 0 8px 28px;
}

.user-menu__identity {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px;
  border-bottom: 1px solid #f0eee6;
}

.user-menu__identity div {
  display: grid;
  min-width: 0;
  gap: 3px;
}

.user-menu__item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 42px;
  padding: 0 10px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: #4d4c48;
  cursor: pointer;
  font-size: 14px;
  text-decoration: none;
  text-align: left;
}

.user-menu__icon {
  color: #5e5d59;
}

.user-menu__item:hover,
.user-menu__item:focus-visible {
  background: #f0eee6;
  color: #141413;
  outline: none;
}

.user-menu__item--button:disabled {
  cursor: wait;
  opacity: 0.6;
}

.nav-toggle {
  display: none;
  place-items: center;
  width: 42px;
  height: 42px;
  margin-left: 12px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: #4d4c48;
  cursor: pointer;
}

.nav-toggle:hover,
.nav-toggle:focus-visible {
  background: #f0eee6;
  outline: none;
}

.main-content {
  position: relative;
  z-index: 1;
  min-height: calc(100svh - 68px);
  padding: clamp(32px, 3vw, 56px) clamp(24px, 4vw, 72px) clamp(48px, 5vw, 96px);
}

.main-content--chat {
  height: calc(100dvh - 68px);
  max-height: calc(100dvh - 68px);
  min-height: 0;
  overflow: hidden;
  padding: 0;
}

.main-content--dashboard {
  height: calc(100dvh - 68px);
  max-height: calc(100dvh - 68px);
  min-height: 0;
  overflow: hidden;
}

.main-content--detection {
  height: calc(100dvh - 68px);
  max-height: calc(100dvh - 68px);
  min-height: 0;
  overflow: hidden;
  padding: 0;
}

.main-content--history {
  height: calc(100dvh - 68px);
  max-height: calc(100dvh - 68px);
  min-height: 0;
  overflow: hidden;
  padding: 0;
}

.main-content--models {
  height: calc(100dvh - 68px);
  max-height: calc(100dvh - 68px);
  min-height: 0;
  overflow: hidden;
  padding: 0;
}

.main-content--datasets {
  height: calc(100dvh - 68px);
  max-height: calc(100dvh - 68px);
  min-height: 0;
  overflow: hidden;
  padding: 0;
}

.main-content--profile {
  height: calc(100dvh - 68px);
  max-height: calc(100dvh - 68px);
  min-height: 0;
  overflow: hidden;
  padding: 0;
}

.content-inner {
  width: 100%;
  max-width: 1840px;
  margin: 0 auto;
}

.content-inner--chat {
  max-width: none;
  height: 100%;
  overflow: hidden;
}

.content-inner--dashboard {
  height: 100%;
  overflow-y: auto;
}

.content-inner--detection {
  max-width: none;
  height: 100%;
  overflow: hidden;
}

.content-inner--history {
  max-width: none;
  height: 100%;
  overflow: hidden;
}

.content-inner--models {
  max-width: none;
  height: 100%;
  overflow: hidden;
}

.content-inner--datasets {
  max-width: none;
  height: 100%;
  overflow: hidden;
}

.content-inner--profile {
  max-width: none;
  height: 100%;
  overflow: hidden;
}

.page-intro {
  margin-bottom: clamp(24px, 2.5vw, 44px);
}

.page-intro h1 {
  margin: 0;
  color: #141413;
  font-family: Georgia, serif;
  font-size: clamp(36px, 4vw, 52px);
  font-weight: 500;
  line-height: 1.15;
}

.workspace-frame {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 18px;
  min-height: clamp(320px, 50vh, 620px);
  padding: clamp(24px, 3vw, 56px);
  border: 1px solid #f0eee6;
  border-radius: 16px;
  background: #faf9f5;
}

.app-shell--image .workspace-frame {
  background: rgba(250, 249, 245, 0.72);
  backdrop-filter: blur(4px);
}

.workspace-frame__icon {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  border-radius: 15px;
  background: #e7fbf7;
  color: #0d6b65;
}

.workspace-frame h2 {
  margin: 0;
  color: #141413;
  font-size: 20px;
  font-weight: 600;
}

.workspace-frame p {
  margin: 6px 0 0;
  color: #87867f;
  font-family: monospace;
  font-size: 12px;
}

@media (max-width: 1120px) {
  .topbar-inner {
    padding-inline: 24px;
  }

  .main-nav {
    margin: 0 16px;
  }

  .nav-item {
    padding-inline: 9px;
  }

  .nav-item span {
    font-size: 13px;
  }
}

@media (max-width: 860px) {
  .topbar-inner {
    padding: 0 16px;
  }

  .nav-toggle {
    display: grid;
  }

  .main-nav {
    position: absolute;
    top: calc(100% + 8px);
    right: 16px;
    left: 16px;
    display: none;
    align-items: stretch;
    justify-content: stretch;
    gap: 3px;
    margin: 0;
    padding: 8px;
    border: 1px solid #f0eee6;
    border-radius: 14px;
    background: #faf9f5;
    box-shadow: rgba(0, 0, 0, 0.07) 0 8px 24px;
  }

  .main-nav.is-open {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }

  .nav-item {
    flex: 0 0 auto;
    width: 100%;
    justify-content: flex-start;
    min-height: 44px;
  }

  .user-summary {
    display: none;
  }

  .user-trigger__arrow {
    display: none;
  }
}

@media (max-width: 540px) {
  .app-shell--image::before {
    background-position: 54% 18%;
    filter: blur(9px);
    opacity: 0.24;
  }

  .main-content:not(.main-content--chat) {
    padding: 30px 16px 48px;
  }

  .main-content--detection {
    padding: 0;
  }

  .main-content--history {
    padding: 0;
  }

  .main-content--models {
    padding: 0;
  }

  .main-content--datasets {
    padding: 0;
  }

  .main-content--profile {
    padding: 0;
  }

  .page-intro {
    margin-bottom: 22px;
  }

  .page-intro h1 {
    font-size: 36px;
  }

  .workspace-frame {
    min-height: 320px;
    padding: 24px;
  }

  .main-nav.is-open {
    grid-template-columns: 1fr;
  }
}

@media (min-width: 1440px) {
  .app-shell--image::before {
    background-position: center 34%;
    opacity: 0.3;
  }

  .topbar-inner {
    padding-inline: clamp(40px, 4vw, 96px);
  }

  .main-content:not(.main-content--chat) {
    padding-inline: clamp(48px, 5vw, 128px);
  }

  .main-content--detection {
    padding: 0;
  }

  .main-content--history {
    padding: 0;
  }

  .main-content--models {
    padding: 0;
  }

  .main-content--datasets {
    padding: 0;
  }

  .main-content--profile {
    padding: 0;
  }

  .workspace-frame {
    min-height: clamp(440px, 52vh, 680px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .nav-item,
  .user-trigger {
    transition: none;
  }
}
</style>
