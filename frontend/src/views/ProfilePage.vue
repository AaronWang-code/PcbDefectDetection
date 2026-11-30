<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { Check, Close, Cpu, Files, Setting, UploadFilled, Warning } from '@element-plus/icons-vue'
import { readDetectionState } from '../data/detectionDemo'
import { readModelState } from '../data/modelDemo'
import { readDatasetState } from '../data/datasetDemo'
import { useUserStore } from '../stores/user'

const STORAGE_KEY = 'pcbguard-profile-demo'
const fallbackProfile = {
  id: 'local-user',
  username: '当前用户',
  email: '未读取账号信息',
  phone: '',
  avatar_url: '',
  roles: ['operator'],
  permissions: ['检测任务创建', '检测任务查看', '模型查看'],
  is_active: true,
}

const userStore = useUserStore()
const editing = ref(false)
const savedMessage = ref('')
const avatarPreview = ref('')
const fileInput = ref(null)
const profile = ref(readProfile())
const form = reactive({
  username: profile.value.username || '',
  email: profile.value.email || '',
  phone: profile.value.phone || '',
})
const stats = reactive({ tasks: 0, defects: 0, models: 0, datasets: 0 })

function readProfile() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null') || userStore.profile || fallbackProfile
  } catch {
    return userStore.profile || fallbackProfile
  }
}

const initial = computed(() => (profile.value.username || '用').slice(0, 1).toUpperCase())
const displayAvatar = computed(() => avatarPreview.value || profile.value.avatar_url || '')
const roleLabel = computed(() => profile.value.roles?.includes('admin') ? '管理员' : '检测操作员')
const permissions = computed(() => profile.value.permissions?.length ? profile.value.permissions : fallbackProfile.permissions)

onMounted(() => {
  const detection = readDetectionState()
  const models = readModelState()
  const datasets = readDatasetState()
  stats.tasks = detection.tasks.length
  stats.defects = detection.tasks.reduce((total, task) => total + Number(task.defects || 0), 0)
  stats.models = models.length
  stats.datasets = datasets.length
})

function startEditing() {
  form.username = profile.value.username || ''
  form.email = profile.value.email || ''
  form.phone = profile.value.phone || ''
  savedMessage.value = ''
  editing.value = true
}

function cancelEditing() {
  avatarPreview.value = ''
  editing.value = false
}

function saveProfile() {
  const nextProfile = {
    ...profile.value,
    username: form.username.trim() || fallbackProfile.username,
    email: form.email.trim() || fallbackProfile.email,
    phone: form.phone.trim(),
    avatar_url: avatarPreview.value || profile.value.avatar_url || '',
    updatedAt: new Date().toLocaleString('zh-CN', { hour12: false }),
  }
  profile.value = nextProfile
  userStore.setProfile(nextProfile)
  localStorage.setItem(STORAGE_KEY, JSON.stringify(nextProfile))
  avatarPreview.value = ''
  editing.value = false
  savedMessage.value = '资料已保存到本地演示空间'
  window.setTimeout(() => { savedMessage.value = '' }, 2600)
}

function chooseAvatar() {
  fileInput.value?.click()
}

function handleAvatar(event) {
  const file = event.target.files?.[0]
  if (!file || !file.type.startsWith('image/')) return
  const reader = new FileReader()
  reader.onload = () => { avatarPreview.value = String(reader.result || '') }
  reader.readAsDataURL(file)
  event.target.value = ''
}

function clearAvatar() {
  avatarPreview.value = ''
  profile.value = { ...profile.value, avatar_url: '' }
}
</script>

<template>
  <div class="profile-page">
    <header class="profile-header">
      <div>
        <h1>个人资料</h1>
        <p>管理账号信息、工作区权限和本地演示设置</p>
      </div>
      <div class="profile-actions">
        <span v-if="savedMessage" class="saved-message"><Check />{{ savedMessage }}</span>
        <button v-if="!editing" class="profile-button profile-button--primary" type="button" @click="startEditing">
          <Setting />编辑资料
        </button>
        <template v-else>
          <button class="profile-button" type="button" @click="cancelEditing"><Close />取消</button>
          <button class="profile-button profile-button--primary" type="button" @click="saveProfile"><Check />保存</button>
        </template>
      </div>
    </header>

    <div class="profile-layout">
      <section class="surface-card profile-identity">
        <div class="avatar-wrap">
          <img v-if="displayAvatar" :src="displayAvatar" alt="头像" class="profile-avatar">
          <span v-else class="profile-avatar profile-avatar--fallback">{{ initial }}</span>
          <span class="active-dot"></span>
        </div>
        <h2>{{ profile.username }}</h2>
        <p class="profile-role">{{ roleLabel }}</p>
        <span class="local-badge"><span></span>本地演示账号</span>
        <div class="identity-divider"></div>
        <div class="identity-line"><span>账号状态</span><strong><Check />正常</strong></div>
        <div class="identity-line"><span>账号 ID</span><code>{{ profile.id }}</code></div>
        <input ref="fileInput" class="visually-hidden" type="file" accept="image/*" @change="handleAvatar">
        <div class="avatar-actions">
          <button type="button" class="profile-button profile-button--wide" @click="chooseAvatar"><UploadFilled />更换头像</button>
          <button v-if="displayAvatar" type="button" class="text-button" @click="clearAvatar">移除头像</button>
        </div>
        <p class="identity-note">头像只保存在当前浏览器，不会上传服务器。</p>
      </section>

      <main class="profile-main">
        <section class="surface-card info-card">
          <div class="section-heading">
            <div><h2>基本信息</h2><p>登录与通知使用的账号信息</p></div>
            <span class="section-index">01 / 资料</span>
          </div>
          <div class="form-grid">
            <label><span>用户名</span><input v-model="form.username" :disabled="!editing" type="text"></label>
            <label><span>邮箱地址</span><input v-model="form.email" :disabled="!editing" type="email"></label>
            <label><span>联系电话</span><input v-model="form.phone" :disabled="!editing" type="tel" placeholder="未设置"></label>
            <label><span>工作区角色</span><input :value="roleLabel" disabled type="text"></label>
          </div>
        </section>

        <section class="stats-section">
          <div class="section-heading"><div><h2>工作区概览</h2><p>来自本地演示数据的实时统计</p></div><span class="section-index">02 / 概览</span></div>
          <div class="stats-grid">
            <article class="stat-card"><span class="stat-icon stat-icon--cyan"><Files /></span><strong>{{ stats.tasks }}</strong><span>检测任务</span></article>
            <article class="stat-card"><span class="stat-icon stat-icon--pink"><Warning /></span><strong>{{ stats.defects }}</strong><span>累计缺陷</span></article>
            <article class="stat-card"><span class="stat-icon stat-icon--purple"><Cpu /></span><strong>{{ stats.models }}</strong><span>模型版本</span></article>
            <article class="stat-card"><span class="stat-icon stat-icon--blue"><Files /></span><strong>{{ stats.datasets }}</strong><span>数据集</span></article>
          </div>
        </section>

        <section class="surface-card permission-card">
          <div class="section-heading"><div><h2>工作区权限</h2><p>当前账号可使用的功能范围</p></div><span class="section-index">03 / 权限</span></div>
          <div class="permission-list">
            <div v-for="permission in permissions" :key="permission" class="permission-item"><Check />{{ permission }}<span>已启用</span></div>
          </div>
          <p class="permission-note">权限配置将在接入真实账号系统后由服务端统一管理。</p>
        </section>
      </main>
    </div>
  </div>
</template>

<style scoped>
.profile-page{display:flex;flex-direction:column;gap:18px;height:100%;min-height:0;overflow:hidden;padding:28px 30px 24px;color:#f4efff;background:linear-gradient(135deg,rgba(25,20,70,.42),rgba(24,49,94,.28))}
.profile-header{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;flex:0 0 auto}.profile-header h1{margin:0;font-size:34px;line-height:1.15;letter-spacing:0}.profile-header p{margin:8px 0 0;color:#c7c2e0;font-size:14px}.profile-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.profile-button{display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:38px;padding:0 14px;border:1px solid rgba(176,160,238,.38);border-radius:8px;background:rgba(63,53,112,.5);color:#eeeaff;cursor:pointer}.profile-button:hover{border-color:#68d8e2;background:rgba(79,69,132,.7)}.profile-button--primary{border-color:rgba(91,221,226,.5);background:rgba(34,128,155,.65);color:#fff}.profile-button--wide{width:100%}.saved-message{display:inline-flex;align-items:center;gap:5px;color:#72e0d8;font-size:13px}.surface-card{border:1px solid rgba(177,163,226,.28);border-radius:12px;background:linear-gradient(145deg,rgba(50,43,101,.76),rgba(35,55,104,.66));box-shadow:0 12px 30px rgba(11,11,43,.2);backdrop-filter:blur(16px)}
.profile-layout{display:grid;grid-template-columns:minmax(240px,.62fr) minmax(0,1.8fr);gap:18px;flex:1;min-height:0;overflow:hidden}.profile-identity{padding:28px 22px;text-align:center;overflow:auto}.avatar-wrap{position:relative;width:92px;height:92px;margin:0 auto 15px}.profile-avatar{display:block;width:92px;height:92px;border-radius:50%;object-fit:cover;border:2px solid rgba(100,223,226,.7)}.profile-avatar--fallback{display:grid;place-items:center;background:linear-gradient(135deg,#31b5c4,#6250ba);color:#fff;font-size:36px;font-weight:700}.active-dot{position:absolute;right:3px;bottom:5px;width:15px;height:15px;border-radius:50%;background:#62e4cf;border:3px solid #373261}.profile-identity h2{margin:0;color:#fff;font-size:22px}.profile-role{margin:6px 0 13px;color:#c0b8df}.local-badge{display:inline-flex;align-items:center;gap:7px;padding:6px 10px;border:1px solid rgba(98,221,222,.35);border-radius:999px;color:#83e5e2;font-size:12px}.local-badge span{width:7px;height:7px;border-radius:50%;background:#67e4d8}.identity-divider{height:1px;margin:24px 0 15px;background:rgba(213,204,255,.15)}.identity-line{display:flex;justify-content:space-between;gap:12px;margin:13px 0;color:#b8b3d3;font-size:13px;text-align:left}.identity-line strong{display:inline-flex;align-items:center;gap:4px;color:#72dfd6;font-weight:500}.identity-line code{max-width:150px;overflow:hidden;color:#e8e3ff;text-overflow:ellipsis}.avatar-actions{margin-top:24px}.text-button{margin-top:10px;border:0;background:transparent;color:#ff9fce;cursor:pointer}.identity-note,.permission-note{margin:16px 0 0;color:#938eae;font-size:12px;line-height:1.6}.profile-main{display:flex;flex-direction:column;gap:18px;min-width:0;min-height:0;overflow-y:auto;padding-right:3px}.info-card,.permission-card{padding:23px}.section-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:18px}.section-heading h2{margin:0;color:#fff;font-size:19px}.section-heading p{margin:5px 0 0;color:#aaa4c5;font-size:13px}.section-index{color:#78dfe2;font-size:11px;letter-spacing:1px;white-space:nowrap}.form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.form-grid label{display:flex;flex-direction:column;gap:8px;color:#bcb5d4;font-size:13px}.form-grid input{box-sizing:border-box;width:100%;height:42px;padding:0 12px;border:1px solid rgba(185,171,229,.28);border-radius:7px;outline:0;background:rgba(23,27,72,.45);color:#f4efff;font:inherit}.form-grid input:focus{border-color:#62dce2;box-shadow:0 0 0 3px rgba(98,220,226,.12)}.form-grid input:disabled{color:#ded8f2;opacity:.86}.form-grid input::placeholder{color:#817c9c}.stats-section{padding:0 2px}.stats-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.stat-card{min-height:112px;padding:15px;border:1px solid rgba(178,163,226,.24);border-radius:10px;background:rgba(44,40,94,.62)}.stat-icon{display:grid;place-items:center;width:32px;height:32px;border-radius:8px;margin-bottom:13px}.stat-icon--cyan{color:#6ce1df;background:rgba(57,181,194,.18)}.stat-icon--pink{color:#ff9ec9;background:rgba(213,79,147,.18)}.stat-icon--purple{color:#c4a4ff;background:rgba(125,85,204,.2)}.stat-icon--blue{color:#93c5ff;background:rgba(73,133,216,.2)}.stat-card strong{display:block;color:#fff;font-size:25px;line-height:1}.stat-card>span:last-child{display:block;margin-top:7px;color:#aaa5c3;font-size:12px}.permission-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.permission-item{display:flex;align-items:center;gap:8px;min-height:42px;padding:0 12px;border:1px solid rgba(182,167,226,.22);border-radius:7px;background:rgba(23,28,76,.38);color:#e8e2fa;font-size:13px}.permission-item svg{color:#70dfd4}.permission-item span{margin-left:auto;color:#6bd9d1;font-size:11px}.visually-hidden{position:absolute;width:1px;height:1px;padding:0;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.profile-header p{display:none}
.section-index{display:none}
.stats-section .section-heading p{display:none}
.permission-card .section-heading p{display:none}
.permission-list{display:flex;flex-wrap:wrap;gap:10px}
.permission-item{flex:0 1 190px;min-width:170px}
.permission-item svg{width:17px;height:17px;flex:0 0 17px}
.identity-line strong{white-space:nowrap}
.identity-line strong svg{width:16px;height:16px;flex:0 0 16px}
.profile-actions .profile-button{min-height:36px;white-space:nowrap}
.profile-actions .profile-button svg{width:18px;height:18px}
.profile-identity{display:flex;flex-direction:column}
.profile-identity .avatar-wrap{order:1}
.profile-identity h2{order:2}
.profile-identity .profile-role{order:3}
.profile-identity .avatar-actions{order:4;margin:12px 0 0}
.profile-identity .avatar-actions .profile-button{width:auto;min-height:0;padding:0;border:0;background:transparent;color:#ff9fce}
.profile-identity .avatar-actions .profile-button svg{display:none}
.profile-identity .identity-divider{order:5}
.profile-identity .identity-line{order:6}
.profile-identity .identity-note{order:7}
.profile-identity .local-badge{display:none}
@media (max-width:760px){.profile-page{overflow-y:auto;padding:20px 16px}.profile-header{display:block}.profile-actions{margin-top:15px}.profile-layout{display:flex;flex-direction:column;overflow:visible}.profile-identity{flex:0 0 auto}.profile-main{overflow:visible}.form-grid{grid-template-columns:1fr}.permission-list{display:grid;grid-template-columns:1fr}.stats-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.section-heading{margin-bottom:14px}}
</style>
