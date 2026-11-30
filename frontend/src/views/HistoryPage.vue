<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import {
  ArrowRight,
  Calendar,
  Check,
  Close,
  DataAnalysis,
  Document,
  Files,
  Filter,
  Refresh,
  Search,
  Warning,
} from '@element-plus/icons-vue'
import { readDetectionState } from '../data/detectionDemo'

const pageSize = 8
const modeOptions = [
  { value: 'single', label: '单图检测' },
  { value: 'batch', label: '批量检测' },
  { value: 'video', label: '视频检测' },
  { value: 'realtime', label: '实时检测' },
]
const statusOptions = [
  { value: 'completed', label: '已完成' },
  { value: 'running', label: '执行中' },
  { value: 'queued', label: '排队中' },
  { value: 'failed', label: '失败' },
  { value: 'cancelled', label: '已取消' },
]
const demoDefects = [
  { type: '少锡', confidence: '96.8%', component: 'C104' },
  { type: '元件偏移', confidence: '91.4%', component: 'R208' },
  { type: '线路异常', confidence: '87.2%', component: 'J12' },
]

const tasks = ref([])
const scenes = ref([])
const keyword = ref('')
const status = ref('')
const mode = ref('')
const scene = ref('')
const currentPage = ref(1)
const selectedTask = ref(null)

function loadState() {
  const state = readDetectionState()
  tasks.value = state.tasks
  scenes.value = state.scenes
}

function handleStorageChange(event) {
  if (!event.key || event.key === 'pcbguard-detection-workbench') loadState()
}

onMounted(() => {
  loadState()
  window.addEventListener('storage', handleStorageChange)
})

onBeforeUnmount(() => window.removeEventListener('storage', handleStorageChange))

const filteredTasks = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  return tasks.value.filter(task => {
    const searchable = `${task.name} ${task.scene} ${task.model}`.toLowerCase()
    return (!query || searchable.includes(query))
      && (!status.value || task.status === status.value)
      && (!mode.value || task.mode === mode.value)
      && (!scene.value || task.scene === scene.value)
  })
})
const totalPages = computed(() => Math.max(1, Math.ceil(filteredTasks.value.length / pageSize)))
const pagedTasks = computed(() => filteredTasks.value.slice((currentPage.value - 1) * pageSize, currentPage.value * pageSize))
const completedCount = computed(() => tasks.value.filter(task => task.status === 'completed').length)
const defectCount = computed(() => tasks.value.reduce((sum, task) => sum + Number(task.defects || 0), 0))
const imageCount = computed(() => tasks.value.reduce((sum, task) => sum + Number(task.count || 0), 0))
const hasFilters = computed(() => Boolean(keyword.value || status.value || mode.value || scene.value))
const detailDefects = computed(() => {
  if (!selectedTask.value?.defects) return []
  const count = Math.min(Number(selectedTask.value.defects), demoDefects.length)
  return demoDefects.slice(0, count)
})

watch([keyword, status, mode, scene], () => { currentPage.value = 1 })
watch(totalPages, () => { if (currentPage.value > totalPages.value) currentPage.value = totalPages.value })

function modeLabel(value) { return modeOptions.find(item => item.value === value)?.label || '检测任务' }
function statusLabel(task) { return task.statusLabel || statusOptions.find(item => item.value === task.status)?.label || '未知状态' }
function statusClass(value) { return `history-status--${value}` }
function clearFilters() {
  keyword.value = ''
  status.value = ''
  mode.value = ''
  scene.value = ''
}
function openDetails(task) { selectedTask.value = task }
function closeDetails() { selectedTask.value = null }
function previousPage() { if (currentPage.value > 1) currentPage.value -= 1 }
function nextPage() { if (currentPage.value < totalPages.value) currentPage.value += 1 }
</script>

<template>
  <div class="history-page">
    <header class="history-header">
      <div>
        <div class="history-title-row"><h1>历史记录</h1><span class="local-badge"><span class="local-dot" />本地任务记录</span></div>
        <p>查看检测任务、缺陷统计和模型执行结果</p>
      </div>
      <button type="button" class="refresh-button" title="刷新本地记录" @click="loadState"><el-icon><Refresh /></el-icon><span>刷新</span></button>
    </header>

    <section class="history-stat-grid" aria-label="历史统计">
      <article class="stat-tile"><span class="stat-icon stat-icon--cyan"><el-icon><Document /></el-icon></span><div><strong>{{ tasks.length }}</strong><span>全部任务</span></div></article>
      <article class="stat-tile"><span class="stat-icon stat-icon--green"><el-icon><Check /></el-icon></span><div><strong>{{ completedCount }}</strong><span>已完成任务</span></div></article>
      <article class="stat-tile"><span class="stat-icon stat-icon--pink"><el-icon><Warning /></el-icon></span><div><strong>{{ defectCount }}</strong><span>累计缺陷</span></div></article>
      <article class="stat-tile"><span class="stat-icon stat-icon--purple"><el-icon><Files /></el-icon></span><div><strong>{{ imageCount }}</strong><span>检测文件</span></div></article>
    </section>

    <section class="history-workspace surface-panel">
      <div class="filter-toolbar">
        <div class="search-field"><el-icon><Search /></el-icon><input v-model="keyword" type="search" placeholder="搜索任务名称、场景或模型" /></div>
        <div class="filter-control"><el-icon><Filter /></el-icon><select v-model="status"><option value="">全部状态</option><option v-for="item in statusOptions" :key="item.value" :value="item.value">{{ item.label }}</option></select></div>
        <div class="filter-control"><select v-model="mode"><option value="">全部模式</option><option v-for="item in modeOptions" :key="item.value" :value="item.value">{{ item.label }}</option></select></div>
        <div class="filter-control"><el-icon><Calendar /></el-icon><select v-model="scene"><option value="">全部场景</option><option v-for="item in scenes" :key="item.id" :value="item.name">{{ item.name }}</option></select></div>
        <button v-if="hasFilters" type="button" class="clear-filter-button" @click="clearFilters"><el-icon><Close /></el-icon>清除筛选</button>
      </div>

      <div class="history-list-area">
        <div class="list-summary"><span>共 {{ filteredTasks.length }} 条记录</span><span v-if="hasFilters">已应用筛选条件</span></div>
        <div v-if="pagedTasks.length" class="history-table-wrap">
          <table class="history-table">
            <thead><tr><th>任务名称</th><th>检测模式</th><th>检测场景</th><th>模型版本</th><th>文件数</th><th>缺陷数</th><th>状态</th><th>创建时间</th><th /></tr></thead>
            <tbody><tr v-for="task in pagedTasks" :key="task.id" class="history-row" @click="openDetails(task)"><td><span class="task-name-cell"><span class="task-file-icon"><el-icon><Document /></el-icon></span><strong>{{ task.name }}</strong></span></td><td>{{ modeLabel(task.mode) }}</td><td>{{ task.scene || '未指定场景' }}</td><td>{{ task.model || '演示模型' }}</td><td>{{ task.count || 0 }}</td><td><span :class="{ 'defect-count': task.defects > 0 }">{{ task.defects || 0 }}</span></td><td><span class="status-pill" :class="statusClass(task.status)">{{ statusLabel(task) }}</span></td><td>{{ task.createdAt }}</td><td><button type="button" class="row-action" aria-label="查看任务详情" @click.stop="openDetails(task)"><el-icon><ArrowRight /></el-icon></button></td></tr></tbody>
          </table>
          <div class="history-card-list"><button v-for="task in pagedTasks" :key="`card-${task.id}`" type="button" class="history-card-row" @click="openDetails(task)"><span class="task-file-icon"><el-icon><Document /></el-icon></span><span class="history-card-copy"><strong>{{ task.name }}</strong><small>{{ modeLabel(task.mode) }} · {{ task.scene || '未指定场景' }}</small><small>{{ task.count || 0 }} 个文件 · {{ task.createdAt }}</small></span><span class="history-card-end"><span class="status-pill" :class="statusClass(task.status)">{{ statusLabel(task) }}</span><el-icon><ArrowRight /></el-icon></span></button></div>
        </div>
        <div v-else class="history-empty"><div class="empty-icon"><el-icon><DataAnalysis /></el-icon></div><strong>{{ hasFilters ? '没有匹配的历史记录' : '暂无历史检测任务' }}</strong><p>{{ hasFilters ? '请调整筛选条件后重试。' : '完成一次本地演示检测后，任务会显示在这里。' }}</p><button v-if="hasFilters" type="button" class="clear-empty-button" @click="clearFilters">清除筛选条件</button></div>
      </div>

      <footer class="history-pagination"><span>第 {{ currentPage }} / {{ totalPages }} 页</span><div><button type="button" :disabled="currentPage === 1" aria-label="上一页" @click="previousPage">上一页</button><button type="button" :disabled="currentPage === totalPages" aria-label="下一页" @click="nextPage">下一页</button></div></footer>
    </section>

    <div v-if="selectedTask" class="drawer-backdrop" @click.self="closeDetails"><aside class="history-drawer" aria-label="任务详情"><header class="drawer-header"><div><span>任务详情</span><h2>{{ selectedTask.name }}</h2></div><button type="button" class="drawer-close" aria-label="关闭详情" @click="closeDetails"><el-icon><Close /></el-icon></button></header><div class="drawer-scroll"><div class="drawer-status-row"><span class="status-pill" :class="statusClass(selectedTask.status)">{{ statusLabel(selectedTask) }}</span><span>{{ selectedTask.createdAt }}</span></div><div class="drawer-metrics"><div><strong>{{ selectedTask.count || 0 }}</strong><span>检测文件</span></div><div><strong>{{ selectedTask.defects || 0 }}</strong><span>发现缺陷</span></div></div><dl class="detail-list"><div><dt>检测模式</dt><dd>{{ modeLabel(selectedTask.mode) }}</dd></div><div><dt>检测场景</dt><dd>{{ selectedTask.scene || '未指定场景' }}</dd></div><div><dt>模型版本</dt><dd>{{ selectedTask.model || '演示模型' }}</dd></div><div><dt>置信度阈值</dt><dd>80%</dd></div><div><dt>IoU 阈值</dt><dd>45%</dd></div></dl><section class="drawer-section"><h3>缺陷摘要</h3><div v-if="detailDefects.length" class="drawer-defect-list"><div v-for="defect in detailDefects" :key="`${selectedTask.id}-${defect.type}`" class="drawer-defect"><span class="defect-dot" /><div><strong>{{ defect.type }}</strong><small>{{ defect.component }} · 置信度 {{ defect.confidence }}</small></div></div></div><div v-else class="drawer-no-defects"><el-icon><Check /></el-icon>该任务未发现缺陷</div></section><p class="drawer-note">当前展示的是本地演示数据，后续可接入真实检测结果和缺陷图片。</p></div></aside></div>
  </div>
</template>

<style scoped>
:global(*) { box-sizing: border-box; }
.history-page { display: flex; flex-direction: column; gap: 18px; height: 100%; min-height: 0; overflow: hidden; padding: clamp(24px, 3vw, 42px) clamp(22px, 4vw, 70px) 18px; color: #332948; }
.history-header { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; flex: 0 0 auto; }
.history-title-row { display: none; }
.history-header h1 { margin: 0; color: #2a2044; font-family: Georgia, serif; font-size: clamp(32px, 3.2vw, 46px); font-weight: 500; line-height: 1.1; }
.history-header p { margin: 0; color: #766b8e; font-size: 14px; }
.local-badge { display: inline-flex; align-items: center; gap: 7px; padding: 6px 10px; border: 1px solid rgba(95, 183, 196, .32); border-radius: 999px; background: rgba(228, 250, 251, .53); color: #2d8792; font-size: 12px; }
.local-dot { width: 7px; height: 7px; border-radius: 50%; background: #55c9d0; box-shadow: 0 0 8px rgba(85, 201, 208, .7); }
.refresh-button, .clear-filter-button, .clear-empty-button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 34px; padding: 0 11px; border: 1px solid rgba(121, 101, 164, .24); border-radius: 8px; background: rgba(255, 255, 255, .39); color: #695b83; cursor: pointer; font-size: 12px; }
.refresh-button:hover, .clear-filter-button:hover, .clear-empty-button:hover { border-color: rgba(73, 165, 181, .5); color: #2c8491; background: rgba(235, 253, 253, .6); }
.history-stat-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; flex: 0 0 auto; }
.stat-tile { display: flex; align-items: center; gap: 12px; min-width: 0; padding: 15px; border: 1px solid rgba(153, 128, 190, .21); border-radius: 12px; background: rgba(255, 255, 255, .39); box-shadow: 0 8px 25px rgba(100, 77, 143, .07); backdrop-filter: blur(10px); }
.stat-icon { display: grid; flex: 0 0 auto; place-items: center; width: 36px; height: 36px; border-radius: 10px; }
.stat-icon--cyan { background: rgba(97, 210, 217, .18); color: #318e9c; }
.stat-icon--green { background: rgba(119, 205, 176, .2); color: #3b9a7c; }
.stat-icon--pink { background: rgba(228, 129, 190, .18); color: #bb5d96; }
.stat-icon--purple { background: rgba(162, 133, 216, .19); color: #8063b0; }
.stat-tile div { display: grid; min-width: 0; gap: 3px; }
.stat-tile strong { color: #34274f; font-size: 22px; line-height: 1; }
.stat-tile span:not(.stat-icon) { color: #817593; font-size: 11px; }
.surface-panel { border: 1px solid rgba(153, 128, 190, .25); border-radius: 14px; background: rgba(250, 248, 255, .43); box-shadow: 0 12px 36px rgba(86, 63, 126, .1); backdrop-filter: blur(12px); }
.history-workspace { display: flex; flex-direction: column; flex: 1 1 auto; min-height: 0; overflow: hidden; }
.filter-toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; padding: 15px; border-bottom: 1px solid rgba(153, 128, 190, .18); }
.search-field, .filter-control { display: flex; align-items: center; gap: 7px; min-height: 35px; padding: 0 10px; border: 1px solid rgba(132, 112, 169, .2); border-radius: 8px; background: rgba(255, 255, 255, .46); color: #806f9a; }
.search-field { flex: 1 1 260px; }
.search-field input, .filter-control select { width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; color: #4c3b68; font-size: 12px; }
.search-field input::placeholder { color: #a197b3; }
.filter-control { flex: 0 1 145px; }
.filter-control select option { background: #faf8ff; color: #3b2b56; }
.clear-filter-button { margin-left: auto; }
.history-list-area { display: flex; flex: 1 1 auto; flex-direction: column; min-height: 0; padding: 0 15px; overflow: hidden; }
.list-summary { display: flex; justify-content: space-between; gap: 12px; padding: 13px 1px 10px; color: #817493; font-size: 11px; }
.history-table-wrap { flex: 1 1 auto; min-height: 0; overflow: auto; }
.history-table { width: 100%; min-width: 920px; border-collapse: separate; border-spacing: 0 5px; color: #5d5070; font-size: 12px; }
.history-table th { padding: 0 11px 5px; color: #897b9d; font-size: 10px; font-weight: 600; text-align: left; white-space: nowrap; }
.history-row { cursor: pointer; transition: background 150ms ease; }
.history-row td { padding: 12px 11px; border-top: 1px solid transparent; border-bottom: 1px solid transparent; background: rgba(255, 255, 255, .43); white-space: nowrap; }
.history-row td:first-child { border-left: 1px solid transparent; border-radius: 8px 0 0 8px; }
.history-row td:last-child { border-right: 1px solid transparent; border-radius: 0 8px 8px 0; }
.history-row:hover td { border-color: rgba(100, 186, 197, .38); background: rgba(232, 253, 253, .56); }
.task-name-cell { display: inline-flex; align-items: center; gap: 9px; min-width: 180px; }
.task-name-cell strong { overflow: hidden; max-width: 190px; color: #403151; font-size: 12px; text-overflow: ellipsis; }
.task-file-icon { display: grid; flex: 0 0 auto; place-items: center; width: 29px; height: 29px; border-radius: 7px; background: rgba(143, 115, 196, .14); color: #8664b8; }
.defect-count { color: #ba5b96; font-weight: 700; }
.status-pill { display: inline-flex; align-items: center; min-height: 22px; padding: 0 7px; border-radius: 999px; font-size: 10px; }
.history-status--completed { background: rgba(78, 178, 151, .14); color: #2d9278; }
.history-status--running { background: rgba(81, 177, 204, .15); color: #2e879e; }
.history-status--queued { background: rgba(148, 122, 196, .15); color: #795caa; }
.history-status--failed { background: rgba(218, 113, 126, .15); color: #b24f62; }
.history-status--cancelled { background: rgba(126, 113, 145, .14); color: #776b85; }
.row-action { display: grid; place-items: center; width: 27px; height: 27px; border: 0; border-radius: 7px; background: transparent; color: #8c7ca2; cursor: pointer; }
.row-action:hover { background: rgba(94, 188, 199, .16); color: #308c98; }
.history-card-list { display: none; }
.history-empty { display: grid; flex: 1 1 auto; place-items: center; align-content: center; min-height: 260px; color: #796b8e; text-align: center; }
.empty-icon { display: grid; place-items: center; width: 50px; height: 50px; margin-bottom: 12px; border-radius: 14px; background: rgba(157, 130, 204, .13); color: #9376bd; }
.history-empty strong { color: #4f3e68; font-size: 15px; }
.history-empty p { margin: 7px 0 15px; font-size: 12px; }
.history-pagination { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 15px; border-top: 1px solid rgba(153, 128, 190, .18); color: #817493; font-size: 11px; }
.history-pagination div { display: flex; gap: 6px; }
.history-pagination button { min-height: 29px; padding: 0 10px; border: 1px solid rgba(132, 112, 169, .22); border-radius: 7px; background: rgba(255, 255, 255, .44); color: #645578; cursor: pointer; font-size: 11px; }
.history-pagination button:hover:not(:disabled) { border-color: rgba(70, 172, 185, .45); color: #2c8793; }
.history-pagination button:disabled { cursor: not-allowed; opacity: .45; }
.drawer-backdrop { position: fixed; z-index: 40; inset: 0; display: flex; justify-content: flex-end; background: rgba(50, 36, 80, .2); backdrop-filter: blur(3px); }
.history-drawer { display: flex; flex-direction: column; width: min(420px, 100%); height: 100%; border-left: 1px solid rgba(144, 120, 182, .26); background: rgba(247, 244, 255, .94); box-shadow: -14px 0 42px rgba(76, 49, 117, .16); }
.drawer-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 15px; padding: 25px 24px 20px; border-bottom: 1px solid rgba(144, 120, 182, .18); }
.drawer-header span { color: #8b7c9c; font-size: 11px; }
.drawer-header h2 { margin: 6px 0 0; color: #38284f; font-size: 19px; font-weight: 650; }
.drawer-close { display: grid; place-items: center; width: 32px; height: 32px; border: 0; border-radius: 8px; background: rgba(133, 106, 179, .1); color: #7d6a96; cursor: pointer; }
.drawer-close:hover { background: rgba(93, 185, 197, .17); color: #2c8691; }
.drawer-scroll { flex: 1 1 auto; overflow-y: auto; padding: 20px 24px 30px; }
.drawer-status-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; color: #827493; font-size: 11px; }
.drawer-metrics { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 18px 0; }
.drawer-metrics div { display: grid; gap: 5px; padding: 14px; border: 1px solid rgba(119, 186, 198, .2); border-radius: 9px; background: rgba(227, 251, 252, .45); }
.drawer-metrics strong { color: #3b2b55; font-size: 22px; }
.drawer-metrics span { color: #817390; font-size: 11px; }
.detail-list { display: grid; gap: 0; margin: 0; padding: 5px 0; border-top: 1px solid rgba(144, 120, 182, .16); border-bottom: 1px solid rgba(144, 120, 182, .16); }
.detail-list div { display: flex; justify-content: space-between; gap: 15px; padding: 11px 0; }
.detail-list dt { color: #897b9a; font-size: 11px; }
.detail-list dd { margin: 0; color: #4d3c63; font-size: 11px; font-weight: 600; text-align: right; }
.drawer-section { margin-top: 23px; }
.drawer-section h3 { margin: 0 0 11px; color: #49365f; font-size: 14px; }
.drawer-defect-list { display: grid; gap: 8px; }
.drawer-defect { display: flex; align-items: center; gap: 9px; padding: 10px; border: 1px solid rgba(218, 132, 188, .2); border-radius: 8px; background: rgba(255, 237, 249, .44); }
.defect-dot { width: 7px; height: 7px; border-radius: 50%; background: #ca6da7; box-shadow: 0 0 7px rgba(202, 109, 167, .55); }
.drawer-defect div { display: grid; gap: 3px; }
.drawer-defect strong { color: #583c62; font-size: 12px; }
.drawer-defect small { color: #8b748e; font-size: 10px; }
.drawer-no-defects { display: flex; align-items: center; gap: 7px; padding: 12px; border-radius: 8px; background: rgba(96, 193, 166, .12); color: #3c987b; font-size: 12px; }
.drawer-note { margin: 25px 0 0; color: #a095ad; font-size: 10px; line-height: 1.6; }
@media (max-width: 1000px) { .history-stat-grid { grid-template-columns: repeat(2, 1fr); } .filter-control { flex-basis: 135px; } }
@media (max-width: 700px) { .history-page { overflow-y: auto; padding: 22px 15px 24px; } .history-header { align-items: flex-start; } .history-header h1 { font-size: 35px; } .history-header p { line-height: 1.6; } .refresh-button span { display: none; } .history-workspace { min-height: 590px; overflow: visible; } .filter-toolbar { align-items: stretch; } .search-field { flex-basis: 100%; } .filter-control { flex: 1 1 30%; } .clear-filter-button { margin-left: 0; } .history-list-area { min-height: 360px; overflow: visible; } .history-table { display: none; } .history-table-wrap { overflow: visible; } .history-card-list { display: grid; gap: 7px; } .history-card-row { display: grid; grid-template-columns: 30px minmax(0, 1fr) auto; align-items: center; gap: 9px; min-height: 68px; padding: 9px; border: 1px solid rgba(145, 120, 183, .17); border-radius: 8px; background: rgba(255, 255, 255, .48); color: #4c3b65; cursor: pointer; text-align: left; } .history-card-row:hover { border-color: rgba(75, 174, 186, .42); background: rgba(232, 253, 253, .6); } .history-card-copy { display: grid; min-width: 0; gap: 4px; } .history-card-copy strong { overflow: hidden; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; } .history-card-copy small { overflow: hidden; color: #8b7b9d; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; } .history-card-end { display: grid; justify-items: end; gap: 6px; color: #8e7da2; } .history-pagination { padding-inline: 0; } }
@media (max-width: 420px) { .history-stat-grid { gap: 8px; } .stat-tile { padding: 11px; } .stat-icon { width: 31px; height: 31px; } .stat-tile strong { font-size: 18px; } .stat-tile span:not(.stat-icon) { font-size: 10px; } .filter-control { flex-basis: 100%; } .drawer-header, .drawer-scroll { padding-inline: 17px; } }
</style>
