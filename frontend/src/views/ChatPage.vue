<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import {
  ChatDotRound,
  Close,
  Delete,
  Document,
  EditPen,
  MagicStick,
  Menu,
  Monitor,
  Paperclip,
  Picture,
  Plus,
  Promotion,
  QuestionFilled,
  Search,
  SetUp,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { chat as sendAgentChat } from '../api/agent'

const STORAGE_KEY = 'pcbguard-chat-v2'
const MAX_ATTACHMENTS = 4
const MAX_FILE_SIZE = 10 * 1024 * 1024

const quickActions = [
  {
    id: 'detection',
    label: '检测分析',
    description: '分析检测结果与缺陷分布',
    icon: Monitor,
    prompt: '请帮我分析最近一次 PCB 检测结果，重点说明缺陷类型和处理建议。',
  },
  {
    id: 'knowledge',
    label: '知识问答',
    description: '查询 PCB 检测规范与知识',
    icon: QuestionFilled,
    prompt: 'PCB 焊点外观检测中，如何区分虚焊和少锡？',
  },
  {
    id: 'report',
    label: '报告生成',
    description: '整理检测数据并生成报告',
    icon: Document,
    prompt: '请根据当前检测数据生成一份简洁的质量分析报告。',
  },
]

const searchQuery = ref('')
const currentSessionId = ref(null)
const sessions = ref(loadSessions())
const inputMessage = ref('')
const pendingAttachments = ref([])
const isResponding = ref(false)
const isDragging = ref(false)
const mobileSessionsOpen = ref(false)
const messageListRef = ref(null)
const composerRef = ref(null)
const fileInputRef = ref(null)

if (sessions.value.length > 0) {
  currentSessionId.value = sessions.value[0].id
}

const currentSession = computed(() => (
  sessions.value.find(session => session.id === currentSessionId.value) || null
))

const filteredSessions = computed(() => {
  const keyword = searchQuery.value.trim().toLowerCase()
  if (!keyword) return sessions.value
  return sessions.value.filter(session => session.title.toLowerCase().includes(keyword))
})

function createId(prefix) {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

function createMessage(role, content, extras = {}) {
  return {
    id: createId('message'),
    role,
    content,
    createdAt: new Date().toISOString(),
    ...extras,
  }
}

function loadSessions() {
  try {
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null')
    if (Array.isArray(stored) && stored.length) {
      return stored.map(session => ({
        ...session,
        messages: (session.messages || []).filter(message => !(
          message.role === 'assistant' &&
          /^Agent 请求失败：(未登录或登录已过期|无效登录凭据)$/.test(message.content || '')
        )),
      }))
    }
  } catch {
    // Ignore malformed local demo data and restore the fixture below.
  }
  return []
}

function persistSessions() {
  const serializable = sessions.value.map(session => ({
    ...session,
    messages: session.messages.map(message => ({
      ...message,
      attachments: message.attachments?.map(({ name, type, size }) => ({ name, type, size })),
    })),
  }))
  localStorage.setItem(STORAGE_KEY, JSON.stringify(serializable))
}

function selectSession(session) {
  currentSessionId.value = session.id
  mobileSessionsOpen.value = false
  scrollToBottom()
}

function createSession() {
  const session = {
    id: createId('session'),
    backendConversationId: null,
    title: '新对话',
    updatedAt: new Date().toISOString(),
    messages: [],
  }
  sessions.value.unshift(session)
  currentSessionId.value = session.id
  mobileSessionsOpen.value = false
  persistSessions()
  nextTick(() => composerRef.value?.focus())
}

async function renameSession(session) {
  try {
    const result = await ElMessageBox.prompt('修改当前会话名称', '重命名会话', {
      confirmButtonText: '保存',
      cancelButtonText: '取消',
      inputValue: session.title,
      inputPlaceholder: '输入会话名称',
      inputValidator: value => value.trim() ? true : '会话名称不能为空',
    })
    const title = result.value.trim()
    session.title = title
    session.updatedAt = new Date().toISOString()
    persistSessions()
  } catch {
    // Cancelled rename requires no action.
  }
}

async function deleteSession(session) {
  try {
    await ElMessageBox.confirm(`确定删除“${session.title}”吗？`, '删除会话', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
    const index = sessions.value.findIndex(item => item.id === session.id)
    sessions.value = sessions.value.filter(item => item.id !== session.id)
    if (currentSessionId.value === session.id) {
      currentSessionId.value = sessions.value[Math.max(0, index - 1)]?.id || null
    }
    persistSessions()
  } catch {
    // Cancelled deletion requires no action.
  }
}

function getAgentLabel(agent) {
  return {
    detection: '检测分析 agent',
    knowledge: '知识库检索 agent',
    report: '报告分析 agent',
    pcb_detection_agent: '检测分析 Agent',
    knowledge_qa_agent: '知识库检索 Agent',
    history_report_agent: '报告分析 Agent',
    supervisor: '主 Agent',
  }[agent] || agent || 'Agent'
}

function updateSessionMeta(session, message) {
  session.updatedAt = new Date().toISOString()
  if (session.title === '新对话' && message) {
    session.title = message.length > 22 ? `${message.slice(0, 22)}…` : message
  }
  sessions.value = [...sessions.value].sort((a, b) => new Date(b.updatedAt) - new Date(a.updatedAt))
}

async function sendMessage(value = inputMessage.value) {
  const content = value.trim()
  if ((!content && pendingAttachments.value.length === 0) || isResponding.value) return

  if (!currentSession.value) createSession()
  const session = currentSession.value
  if (!session) return

  const attachments = pendingAttachments.value.map(({ id, name, type, size, previewUrl }) => ({ id, name, type, size, previewUrl }))
  session.messages.push(createMessage('user', content || '请分析我上传的图片。', { attachments }))
  updateSessionMeta(session, content || '图片检测分析')
  inputMessage.value = ''
  pendingAttachments.value = []
  isResponding.value = true
  persistSessions()
  scrollToBottom()

  try {
    const payload = {
      message: content || '请分析我上传的图片。',
    }
    if (Number.isInteger(session.backendConversationId)) {
      payload.conversation_id = session.backendConversationId
    }
    const result = await sendAgentChat(payload)
    if (result?.conversation?.id) {
      session.backendConversationId = result.conversation.id
    }
    const toolCalls = (result?.tool_events || []).map(event => ({
      label: getAgentLabel(event.agent),
      status: 'completed',
    }))
    session.messages.push(createMessage(
      'assistant',
      result?.message?.content || 'Agent 未返回文本结果。',
      { toolCalls },
    ))
    updateSessionMeta(session)
    persistSessions()
    scrollToBottom()
  } catch (error) {
    if (error.response?.status === 401) return
    session.messages.push(createMessage(
      'assistant',
      `Agent 请求失败：${error.message || '后端暂时不可用'}`,
    ))
    updateSessionMeta(session)
    persistSessions()
    scrollToBottom()
  } finally {
    isResponding.value = false
  }
}

function useQuickAction(action) {
  inputMessage.value = action.prompt
  nextTick(() => composerRef.value?.focus())
}

function handleKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    sendMessage()
  }
}

function openFilePicker() {
  fileInputRef.value?.click()
}

function handleFileInput(event) {
  addFiles(event.target.files)
  event.target.value = ''
}

function handleDrop(event) {
  event.preventDefault()
  isDragging.value = false
  addFiles(event.dataTransfer.files)
}

function addFiles(fileList) {
  const files = Array.from(fileList || [])
  for (const file of files) {
    if (!file.type.startsWith('image/')) {
      ElMessage.warning('目前只支持图片附件')
      continue
    }
    if (file.size > MAX_FILE_SIZE) {
      ElMessage.warning('单个图片不能超过 10MB')
      continue
    }
    if (pendingAttachments.value.length >= MAX_ATTACHMENTS) {
      ElMessage.warning(`最多添加 ${MAX_ATTACHMENTS} 张图片`)
      break
    }
    pendingAttachments.value.push({
      id: createId('attachment'),
      name: file.name,
      type: file.type,
      size: file.size,
      previewUrl: URL.createObjectURL(file),
    })
  }
}

function removeAttachment(attachment) {
  URL.revokeObjectURL(attachment.previewUrl)
  pendingAttachments.value = pendingAttachments.value.filter(item => item.id !== attachment.id)
}

function formatSessionTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const now = new Date()
  if (date.toDateString() === now.toDateString()) {
    return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  }
  return date.toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' })
}

function formatMessageTime(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

function scrollToBottom() {
  nextTick(() => {
    if (messageListRef.value) messageListRef.value.scrollTop = messageListRef.value.scrollHeight
  })
}

watch(() => currentSession.value?.messages.length, scrollToBottom)

onBeforeUnmount(() => {
  pendingAttachments.value.forEach(attachment => URL.revokeObjectURL(attachment.previewUrl))
})
</script>

<template>
  <div class="chat-page" @dragover.prevent="isDragging = true" @dragleave.self="isDragging = false" @drop="handleDrop">
    <div v-if="mobileSessionsOpen" class="mobile-sessions-backdrop" @click="mobileSessionsOpen = false" />

    <aside class="session-sidebar" :class="{ 'is-open': mobileSessionsOpen }" aria-label="对话记录">
      <div class="session-sidebar__header">
        <div>
          <h2>对话记录</h2>
          <p>保留你的检测工作上下文</p>
        </div>
        <button class="icon-button icon-button--sidebar-close" type="button" aria-label="关闭对话记录" title="关闭" @click="mobileSessionsOpen = false">
          <el-icon :size="17"><Close /></el-icon>
        </button>
      </div>

      <button class="new-chat-button" type="button" @click="createSession">
        <el-icon :size="17" aria-hidden="true"><Plus /></el-icon>
        <span>新建对话</span>
      </button>

      <label class="session-search">
        <el-icon :size="16" aria-hidden="true"><Search /></el-icon>
        <input v-model="searchQuery" type="search" placeholder="搜索对话" aria-label="搜索对话" />
      </label>

      <div class="session-list">
        <button
          v-for="session in filteredSessions"
          :key="session.id"
          type="button"
          class="session-item"
          :class="{ 'is-active': currentSessionId === session.id }"
          @click="selectSession(session)"
        >
          <el-icon class="session-item__icon" :size="17" aria-hidden="true"><ChatDotRound /></el-icon>
          <span class="session-item__body">
            <strong>{{ session.title }}</strong>
            <small>{{ formatSessionTime(session.updatedAt) }}</small>
          </span>
          <span class="session-item__actions" @click.stop>
            <button type="button" aria-label="重命名会话" title="重命名" @click="renameSession(session)">
              <el-icon :size="14"><EditPen /></el-icon>
            </button>
            <button type="button" aria-label="删除会话" title="删除" @click="deleteSession(session)">
              <el-icon :size="14"><Delete /></el-icon>
            </button>
          </span>
        </button>

        <div v-if="filteredSessions.length === 0" class="session-empty">没有找到匹配的对话</div>
      </div>

      <div class="session-sidebar__footer">
        <span class="status-dot" aria-hidden="true" />
        <span>LangChain Agent</span>
      </div>
    </aside>

    <section class="chat-workspace" aria-label="智能助手对话">
      <header class="chat-header">
        <button class="icon-button mobile-session-toggle" type="button" aria-label="打开对话记录" title="对话记录" @click="mobileSessionsOpen = true">
          <el-icon :size="19"><Menu /></el-icon>
        </button>
        <div class="chat-header__identity">
          <span class="assistant-mark" aria-hidden="true"><el-icon :size="17"><MagicStick /></el-icon></span>
          <div>
            <h1>{{ currentSession?.title || '新对话' }}</h1>
            <p>PCB 智能助手</p>
          </div>
        </div>
        <button class="header-new-chat" type="button" aria-label="新建对话" title="新建对话" @click="createSession">
          <el-icon :size="18"><Plus /></el-icon>
        </button>
      </header>

      <div ref="messageListRef" class="message-list">
        <div v-if="!currentSession || currentSession.messages.length === 0" class="welcome-state">
          <div class="welcome-state__mark"><el-icon :size="28"><MagicStick /></el-icon></div>
          <h2>今天需要什么帮助？</h2>
          <p>可以直接描述检测问题，助手会在同一段对话中协助你完成分析、问答和报告整理。</p>
          <div class="quick-actions" aria-label="快捷能力">
            <button v-for="action in quickActions" :key="action.id" type="button" class="quick-action" @click="useQuickAction(action)">
              <span class="quick-action__icon"><el-icon :size="18"><component :is="action.icon" /></el-icon></span>
              <span>
                <strong>{{ action.label }}</strong>
                <small>{{ action.description }}</small>
              </span>
            </button>
          </div>
        </div>

        <div v-else class="messages">
          <article v-for="message in currentSession.messages" :key="message.id" class="message" :class="`message--${message.role}`">
            <div v-if="message.role === 'assistant'" class="message-avatar message-avatar--assistant" aria-hidden="true">
              <el-icon :size="16"><MagicStick /></el-icon>
            </div>
            <div class="message-column">
              <div v-if="message.toolCalls?.length" class="tool-calls">
                <span v-for="tool in message.toolCalls" :key="tool.label" class="tool-call" :class="{ 'is-complete': tool.status === 'completed' }">
                  <el-icon :size="13"><SetUp /></el-icon>
                  {{ tool.label }}
                  <span v-if="tool.status === 'completed'">已完成</span>
                </span>
              </div>
              <div v-if="message.attachments?.length" class="message-attachments">
                <div v-for="attachment in message.attachments" :key="attachment.id || attachment.name" class="message-attachment">
                  <img v-if="attachment.previewUrl" :src="attachment.previewUrl" :alt="attachment.name" />
                  <el-icon v-else :size="18"><Picture /></el-icon>
                  <span>{{ attachment.name }}</span>
                </div>
              </div>
              <div class="message-bubble">
                <p>{{ message.content }}</p>
              </div>
              <time class="message-time">{{ formatMessageTime(message.createdAt) }}</time>
            </div>
            <div v-if="message.role === 'user'" class="message-avatar message-avatar--user" aria-hidden="true">我</div>
          </article>
        </div>

        <article v-if="isResponding" class="message message--assistant message--responding">
          <div class="message-avatar message-avatar--assistant" aria-hidden="true"><el-icon :size="16"><MagicStick /></el-icon></div>
          <div class="message-column">
            <div class="tool-call tool-call--running"><el-icon :size="13"><SetUp /></el-icon>正在判断适合的 agent<span class="loading-dots"><i /><i /><i /></span></div>
            <div class="typing-indicator"><i /><i /><i /></div>
          </div>
        </article>
      </div>

      <div class="composer" :class="{ 'is-dragging': isDragging }" tabindex="-1">
        <div v-if="isDragging" class="drop-overlay">松开鼠标添加图片</div>
        <div v-if="pendingAttachments.length" class="attachment-strip">
          <div v-for="attachment in pendingAttachments" :key="attachment.id" class="attachment-preview">
            <img :src="attachment.previewUrl" :alt="attachment.name" />
            <button type="button" aria-label="移除附件" title="移除附件" @click="removeAttachment(attachment)"><el-icon :size="13"><Close /></el-icon></button>
          </div>
        </div>
        <textarea
          ref="composerRef"
          v-model="inputMessage"
          rows="1"
          :disabled="isResponding"
          placeholder="输入消息，描述你想分析的内容…"
          aria-label="输入消息"
          @keydown="handleKeydown"
        />
        <div class="composer-footer">
          <div class="composer-tools">
            <input ref="fileInputRef" type="file" accept="image/*" multiple hidden @change="handleFileInput" />
            <button type="button" class="composer-tool" aria-label="添加图片" title="添加图片" @click="openFilePicker">
              <el-icon :size="18"><Paperclip /></el-icon>
            </button>
            <span>支持图片附件 · Shift+Enter 换行</span>
          </div>
          <button type="button" class="send-button" :disabled="isResponding || (!inputMessage.trim() && !pendingAttachments.length)" aria-label="发送消息" title="发送消息" @click="sendMessage()">
            <el-icon :size="18"><Promotion /></el-icon>
          </button>
        </div>
      </div>
      <p class="chat-disclaimer">回复由后端 LangChain Agent 生成，检测结论请以真实任务结果为准。</p>
    </section>
  </div>
</template>

<style scoped>
.chat-page {
  position: relative;
  display: grid;
  grid-template-columns: 272px minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  border: 0;
  border-radius: 0;
  background: rgba(238, 230, 250, 0.18);
  color: #3b2f50;
  backdrop-filter: blur(12px);
}

.session-sidebar {
  display: flex;
  min-width: 0;
  min-height: 0;
  height: 100%;
  flex-direction: column;
  overflow: hidden;
  padding: 20px 14px 14px;
  border-right: 1px solid rgba(122, 91, 164, 0.18);
  background: rgba(226, 215, 243, 0.3);
  backdrop-filter: blur(16px);
}

.session-sidebar__header,
.chat-header,
.composer-footer,
.session-sidebar__footer,
.session-item,
.session-item__body,
.composer-tools,
.chat-header__identity,
.message,
.tool-call,
.tool-calls,
.message-attachment {
  display: flex;
  align-items: center;
}

.session-sidebar__header {
  justify-content: space-between;
  gap: 10px;
  padding: 0 6px 18px;
}

.session-sidebar__header h2,
.session-sidebar__header p,
.chat-header h1,
.chat-header p,
.welcome-state h2,
.welcome-state p,
.message-bubble p,
.chat-disclaimer {
  margin: 0;
}

.session-sidebar__header h2 {
  color: #3e3154;
  font-size: 16px;
  font-weight: 700;
}

.session-sidebar__header p {
  margin-top: 5px;
  color: #78698a;
  font-size: 11px;
}

.icon-button,
.header-new-chat,
.session-item__actions button,
.composer-tool,
.send-button,
.attachment-preview button {
  display: grid;
  place-items: center;
  border: 0;
  cursor: pointer;
}

.icon-button,
.header-new-chat {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.24);
  color: #6c5687;
}

.icon-button:hover,
.header-new-chat:hover,
.composer-tool:hover {
  background: rgba(255, 255, 255, 0.46);
  color: #4f3b6a;
}

.icon-button--sidebar-close { display: none; }

.new-chat-button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 42px;
  margin-bottom: 14px;
  border: 1px solid rgba(127, 91, 175, 0.34);
  border-radius: 10px;
  background: rgba(214, 192, 237, 0.3);
  color: #4e3969;
  cursor: pointer;
  font-size: 13px;
  font-weight: 700;
}

.new-chat-button:hover { background: rgba(214, 192, 237, 0.48); }

.session-search {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 36px;
  padding: 0 10px;
  border: 1px solid rgba(126, 96, 165, 0.2);
  border-radius: 9px;
  background: rgba(255, 251, 255, 0.22);
  color: #78668c;
}

.session-search:focus-within { border-color: rgba(121, 88, 175, 0.62); }

.session-search input {
  width: 100%;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  color: #3f3355;
  font: inherit;
  font-size: 12px;
}

.session-search input::placeholder { color: #827295; }

.session-list {
  display: grid;
  align-content: start;
  grid-auto-rows: 62px;
  gap: 4px;
  flex: 1 1 0;
  min-height: 0;
  height: auto;
  margin-top: 14px;
  overflow-x: hidden;
  overflow-y: scroll;
  scrollbar-color: rgba(127, 221, 255, 0.3) transparent;
}

.session-item {
  position: relative;
  width: 100%;
  height: 62px;
  min-height: 62px;
  min-width: 0;
  gap: 9px;
  padding: 10px 9px;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: #bad0e3;
  cursor: pointer;
  text-align: left;
}

.session-item:hover { background: rgba(215, 195, 237, 0.25); }
.session-item.is-active { border-color: rgba(126, 90, 177, 0.3); background: rgba(211, 190, 235, 0.38); color: #3e2e55; }
.session-item__icon { flex: 0 0 auto; color: #765fa0; }

.session-item__body {
  min-width: 0;
  flex: 1;
  align-items: flex-start;
  flex-direction: column;
  gap: 4px;
}

.session-item__body strong {
  width: 100%;
  overflow: hidden;
  color: #17131e;
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.session-item__body small { color: #5f596b; font-size: 10px; }

.session-item__actions {
  display: none;
  gap: 2px;
}

.session-item:hover .session-item__actions,
.session-item.is-active .session-item__actions { display: flex; }

.session-item__actions button {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: transparent;
  color: #806d93;
}

.session-item__actions button:hover { background: rgba(255, 255, 255, 0.42); color: #50376c; }
.session-item__actions button:last-child:hover { color: #b85f78; }

.session-empty {
  padding: 18px 8px;
  color: #806e92;
  font-size: 12px;
  text-align: center;
}

.session-sidebar__footer {
  gap: 8px;
  padding: 14px 7px 0;
  border-top: 1px solid rgba(122, 91, 164, 0.16);
  color: #806e92;
  font-size: 11px;
}

.status-dot { width: 7px; height: 7px; border-radius: 50%; background: #43bcb4; box-shadow: 0 0 12px rgba(67, 188, 180, 0.55); }

.chat-workspace {
  display: flex;
  min-width: 0;
  min-height: 0;
  flex-direction: column;
  background: rgba(244, 238, 252, 0.2);
  backdrop-filter: blur(10px);
}

.chat-header {
  justify-content: space-between;
  gap: 12px;
  min-height: 68px;
  padding: 0 24px;
  border-bottom: 1px solid rgba(122, 91, 164, 0.16);
  background: rgba(248, 243, 253, 0.28);
}

.chat-header__identity { min-width: 0; gap: 10px; }
.assistant-mark,
.welcome-state__mark {
  display: grid;
  flex: 0 0 auto;
  place-items: center;
  border: 1px solid rgba(93, 153, 166, 0.38);
  background: rgba(192, 232, 232, 0.32);
  color: #348d98;
  box-shadow: 0 0 20px rgba(100, 174, 182, 0.12);
}

.assistant-mark { width: 34px; height: 34px; border-radius: 10px; }
.chat-header h1 { overflow: hidden; color: #3d3052; font-size: 15px; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.chat-header p { margin-top: 3px; color: #796a8b; font-size: 11px; }
.mobile-session-toggle { display: none; }

.message-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 32px clamp(18px, 5vw, 96px) 22px;
  scrollbar-color: rgba(127, 221, 255, 0.32) transparent;
}

.welcome-state {
  display: flex;
  align-items: center;
  max-width: 700px;
  min-height: 100%;
  margin: 0 auto;
  flex-direction: column;
  justify-content: center;
  text-align: center;
}

.welcome-state__mark { width: 58px; height: 58px; margin-bottom: 18px; border-radius: 17px; }
.welcome-state h2 { color: #3e3154; font-size: clamp(24px, 3vw, 34px); font-weight: 600; }
.welcome-state > p { max-width: 520px; margin-top: 10px; color: #746483; font-size: 13px; line-height: 1.7; }

.quick-actions {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  width: 100%;
  margin-top: 28px;
}

.quick-action {
  display: flex;
  min-width: 0;
  gap: 10px;
  padding: 14px;
  border: 1px solid rgba(126, 96, 165, 0.2);
  border-radius: 11px;
  background: rgba(247, 240, 253, 0.3);
  color: #4b3a60;
  cursor: pointer;
  text-align: left;
  transition: background 160ms ease, border-color 160ms ease, transform 160ms ease;
}

.quick-action:hover { border-color: rgba(112, 79, 165, 0.52); background: rgba(247, 240, 253, 0.5); transform: translateY(-2px); }
.quick-action__icon { display: grid; flex: 0 0 auto; place-items: center; width: 30px; height: 30px; border-radius: 8px; background: rgba(189, 231, 231, 0.32); color: #348d98; }
.quick-action > span:last-child { display: grid; min-width: 0; gap: 5px; }
.quick-action strong { font-size: 12px; }
.quick-action small { color: #7c6c8d; font-size: 10px; line-height: 1.35; }

.messages { display: grid; gap: 26px; max-width: 840px; margin: 0 auto; }
.message { align-items: flex-start; gap: 10px; }
.message--user { justify-content: flex-end; }
.message-avatar { display: grid; flex: 0 0 auto; place-items: center; width: 30px; height: 30px; border-radius: 9px; font-size: 11px; font-weight: 700; }
.message-avatar--assistant { border: 1px solid rgba(93, 153, 166, 0.38); background: rgba(192, 232, 232, 0.3); color: #348d98; }
.message-avatar--user { background: linear-gradient(135deg, rgba(198, 227, 231, 0.8), rgba(214, 194, 239, 0.82)); color: #4a3a5c; }
.message-column { display: grid; min-width: 0; max-width: min(74%, 660px); gap: 6px; }
.message--user .message-column { align-items: flex-end; }
.message-bubble { padding: 12px 15px; border: 1px solid rgba(126, 96, 165, 0.22); border-radius: 4px 14px 14px 14px; background: rgba(247, 240, 253, 0.5); color: #403352; line-height: 1.7; backdrop-filter: blur(8px); }
.message--user .message-bubble { border: 1px solid rgba(115, 88, 155, 0.22); border-radius: 14px 4px 14px 14px; background: linear-gradient(135deg, rgba(205, 231, 233, 0.68), rgba(220, 204, 239, 0.72)); color: #403352; }
.message-bubble p { white-space: pre-wrap; word-break: break-word; }
.message-time { padding: 0 3px; color: #827295; font-size: 10px; }
.message--user .message-time { text-align: right; }

.tool-calls { flex-wrap: wrap; gap: 6px; }
.tool-call { gap: 5px; width: fit-content; padding: 5px 8px; border: 1px solid rgba(126, 96, 165, 0.2); border-radius: 6px; background: rgba(235, 224, 247, 0.36); color: #6a577d; font-size: 10px; }
.tool-call span { color: #338f88; }
.tool-call--running { margin-bottom: 4px; border-color: rgba(89, 151, 163, 0.4); color: #557a83; }
.loading-dots { display: inline-flex; gap: 3px; margin-left: 2px; }
.loading-dots i, .typing-indicator i { width: 4px; height: 4px; border-radius: 50%; background: #4ea6aa; animation: chat-pulse 1.2s infinite ease-in-out; }
.loading-dots i:nth-child(2), .typing-indicator i:nth-child(2) { animation-delay: 120ms; }
.loading-dots i:nth-child(3), .typing-indicator i:nth-child(3) { animation-delay: 240ms; }
.typing-indicator { display: flex; gap: 5px; padding: 10px 4px; }

.message-attachments { flex-wrap: wrap; gap: 6px; }
.message-attachment { gap: 6px; padding: 5px 7px; border: 1px solid rgba(126, 96, 165, 0.2); border-radius: 7px; background: rgba(247, 240, 253, 0.36); color: #665274; font-size: 10px; }
.message-attachment img { width: 28px; height: 28px; border-radius: 4px; object-fit: cover; }

.composer {
  position: relative;
  width: min(840px, calc(100% - 36px));
  margin: 0 auto;
  border: 1px solid rgba(126, 96, 165, 0.28);
  border-radius: 14px;
  background: rgba(248, 242, 253, 0.48);
  box-shadow: 0 8px 30px rgba(85, 59, 112, 0.1);
  backdrop-filter: blur(12px);
  transition: border-color 160ms ease, background 160ms ease;
}

.composer:focus-within,
.composer.is-dragging { border-color: rgba(111, 78, 164, 0.72); background: rgba(248, 242, 253, 0.62); }
.composer textarea { display: block; width: 100%; min-height: 48px; max-height: 140px; resize: vertical; padding: 14px 16px 5px; border: 0; outline: 0; background: transparent; color: #3f3355; font: inherit; font-size: 13px; line-height: 1.5; }
.composer textarea::placeholder { color: #7f6e91; }
.composer textarea:disabled { cursor: wait; opacity: 0.7; }
.composer-footer { justify-content: space-between; gap: 10px; padding: 5px 8px 8px 10px; }
.composer-tools { min-width: 0; gap: 7px; color: #7a688d; font-size: 10px; }
.composer-tools span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.composer-tool { width: 30px; height: 30px; border-radius: 8px; background: rgba(255, 255, 255, 0.2); color: #6f5b87; }
.send-button { width: 34px; height: 34px; border-radius: 9px; background: rgba(116, 190, 194, 0.76); color: #324653; }
.send-button:hover:not(:disabled) { background: rgba(116, 190, 194, 0.98); }
.send-button:disabled { cursor: not-allowed; opacity: 0.35; }
.attachment-strip { display: flex; gap: 7px; padding: 9px 12px 0; }
.attachment-preview { position: relative; width: 48px; height: 48px; }
.attachment-preview img { width: 100%; height: 100%; border: 1px solid rgba(126, 96, 165, 0.28); border-radius: 7px; object-fit: cover; }
.attachment-preview button { position: absolute; top: -6px; right: -6px; width: 18px; height: 18px; border-radius: 50%; background: rgba(231, 216, 243, 0.88); color: #5c4775; }
.drop-overlay { position: absolute; z-index: 2; inset: 4px; display: grid; place-items: center; border: 1px dashed #7b63a3; border-radius: 10px; background: rgba(239, 231, 250, 0.82); color: #5d4777; font-size: 12px; pointer-events: none; }
.chat-disclaimer { padding: 9px 16px 14px; color: #796a8b; font-size: 10px; text-align: center; }
.mobile-sessions-backdrop { display: none; }

@keyframes chat-pulse { 0%, 80%, 100% { opacity: 0.3; transform: scale(0.8); } 40% { opacity: 1; transform: scale(1); } }

@media (max-width: 760px) {
  .chat-page { display: block; height: 100%; min-height: 0; border-radius: 0; border-right: 0; border-left: 0; }
  .session-sidebar { position: absolute; z-index: 30; top: 0; bottom: 0; left: 0; width: min(84vw, 300px); transform: translateX(-102%); transition: transform 180ms ease; box-shadow: 12px 0 30px rgba(72, 48, 99, 0.18); }
  .session-sidebar.is-open { transform: translateX(0); }
  .icon-button--sidebar-close, .mobile-session-toggle { display: grid; }
  .mobile-sessions-backdrop { position: absolute; z-index: 20; inset: 0; display: block; background: rgba(73, 53, 98, 0.2); }
  .chat-header { min-height: 62px; padding: 0 14px; }
  .chat-header__identity { flex: 1; }
  .message-list { padding: 24px 14px 18px; }
  .quick-actions { grid-template-columns: 1fr; max-width: 420px; margin-top: 22px; }
  .quick-action { align-items: center; }
  .message-column { max-width: 82%; }
  .composer { width: calc(100% - 24px); }
}

@media (max-width: 420px) {
  .welcome-state h2 { font-size: 24px; }
  .welcome-state > p { font-size: 12px; }
  .message-column { max-width: 86%; }
  .composer-tools span { display: none; }
}
</style>
