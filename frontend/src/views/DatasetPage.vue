<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Check, Close, DataAnalysis, Document, Files, FolderOpened, Grid, Plus, Refresh, Search, Setting, UploadFilled, Warning } from '@element-plus/icons-vue'
import { createDatasetId, readDatasetState, saveDatasetState } from '../data/datasetDemo'

const statusOptions = [
  { value: 'ready', label: '可用' },
  { value: 'validating', label: '校验中' },
  { value: 'warning', label: '有警告' },
  { value: 'invalid', label: '校验失败' },
  { value: 'archived', label: '已归档' },
]
const formatOptions = ['YOLO', 'COCO', 'ImageFolder', 'VOC', '自定义']
const sceneOptions = ['表面贴装检测', '焊点质量检测', '元件装配检测']

const datasets = ref([])
const keyword = ref('')
const statusFilter = ref('')
const formatFilter = ref('')
const selectedId = ref('')
const showCreateDialog = ref(false)
const isScanning = ref(false)
const isValidating = ref(false)
const newName = ref('')
const newDescription = ref('')
const newFormat = ref('YOLO')
const newVersion = ref('v1.0')
const newScene = ref('表面贴装检测')
const pickedFiles = ref([])
let scanTimer
let validateTimer

function loadDatasets() {
  datasets.value = readDatasetState()
  if (!selectedId.value && datasets.value[0]) selectedId.value = datasets.value[0].id
}
onMounted(() => { loadDatasets(); window.addEventListener('storage', loadDatasets) })
onBeforeUnmount(() => { window.removeEventListener('storage', loadDatasets); window.clearTimeout(scanTimer); window.clearTimeout(validateTimer) })

const filteredDatasets = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  return datasets.value.filter(dataset => {
    const text = `${dataset.name} ${dataset.description} ${dataset.path} ${dataset.format}`.toLowerCase()
    return (!query || text.includes(query)) && (!statusFilter.value || dataset.status === statusFilter.value) && (!formatFilter.value || dataset.format === formatFilter.value)
  })
})
const selectedDataset = computed(() => datasets.value.find(dataset => dataset.id === selectedId.value) || null)
const readyCount = computed(() => datasets.value.filter(dataset => dataset.status === 'ready').length)
const imageCount = computed(() => datasets.value.reduce((sum, dataset) => sum + Number(dataset.imageCount || 0), 0))
const archivedCount = computed(() => datasets.value.filter(dataset => dataset.status === 'archived').length)
const hasFilters = computed(() => Boolean(keyword.value || statusFilter.value || formatFilter.value))

function statusLabel(value) { return statusOptions.find(item => item.value === value)?.label || value }
function statusClass(value) { return `dataset-status--${value}` }
function validationClass(value) { return `validation-status--${value}` }
function clearFilters() { keyword.value = ''; statusFilter.value = ''; formatFilter.value = '' }
function selectDataset(dataset) { selectedId.value = dataset.id }
function persist() { saveDatasetState(datasets.value) }
function resetForm() { newName.value = ''; newDescription.value = ''; newFormat.value = 'YOLO'; newVersion.value = 'v1.0'; newScene.value = '表面贴装检测'; pickedFiles.value = [] }
function handleFiles(event) { pickedFiles.value = Array.from(event.target.files || []) }

function createDataset() {
  if (!newName.value.trim()) return
  const totalSize = pickedFiles.value.reduce((sum, file) => sum + file.size, 0)
  const dataset = { id: createDatasetId(), name: newName.value.trim(), description: newDescription.value.trim() || '本地新增演示数据集', format: newFormat.value, version: newVersion.value.trim() || 'v1.0', status: 'warning', path: `/local/${newName.value.trim()}`, yamlPath: newFormat.value === 'YOLO' ? `/local/${newName.value.trim()}/data.yaml` : '', imageCount: pickedFiles.value.length || 0, classCount: 0, size: totalSize ? `${(totalSize / 1024 / 1024).toFixed(1)} MB` : '待扫描', classes: [], scenes: [newScene.value], statistics: { train: 0, validation: 0, test: 0 }, validation: { status: 'warning', checkedAt: '未校验', errors: [], warnings: ['新数据集尚未完成校验'] }, createdAt: '刚刚', updatedAt: '刚刚' }
  datasets.value = [dataset, ...datasets.value]
  selectedId.value = dataset.id
  showCreateDialog.value = false
  resetForm()
  persist()
}

function simulateScan() {
  if (!selectedDataset.value || isScanning.value || selectedDataset.value.status === 'archived') return
  isScanning.value = true
  window.clearTimeout(scanTimer)
  scanTimer = window.setTimeout(() => {
    const target = datasets.value.find(item => item.id === selectedDataset.value.id)
    target.imageCount = target.imageCount || 1860
    target.classCount = target.classCount || 4
    target.size = target.size === '待扫描' ? '620 MB' : target.size
    target.classes = target.classes.length ? target.classes : ['少锡', '虚焊', '元件偏移', '线路异常']
    target.statistics = { train: Math.round(target.imageCount * .7), validation: Math.round(target.imageCount * .2), test: Math.round(target.imageCount * .1) }
    target.updatedAt = '刚刚'
    isScanning.value = false
    persist()
  }, 850)
}

function simulateValidation() {
  if (!selectedDataset.value || isValidating.value || selectedDataset.value.status === 'archived') return
  isValidating.value = true
  const target = datasets.value.find(item => item.id === selectedDataset.value.id)
  target.status = 'validating'
  target.validation.status = 'validating'
  persist()
  window.clearTimeout(validateTimer)
  validateTimer = window.setTimeout(() => {
    target.status = target.validation.warnings?.length ? 'warning' : 'ready'
    target.validation.status = target.status === 'warning' ? 'warning' : 'passed'
    target.validation.checkedAt = '刚刚'
    isValidating.value = false
    target.updatedAt = '刚刚'
    persist()
  }, 1000)
}

function archiveDataset() {
  if (!selectedDataset.value || selectedDataset.value.status === 'archived') return
  const target = datasets.value.find(item => item.id === selectedDataset.value.id)
  target.status = 'archived'
  target.updatedAt = '刚刚'
  persist()
}

function toggleScene(scene) {
  if (!selectedDataset.value || selectedDataset.value.status === 'archived') return
  const target = datasets.value.find(item => item.id === selectedDataset.value.id)
  target.scenes = target.scenes.includes(scene) ? target.scenes.filter(item => item !== scene) : [...target.scenes, scene]
  persist()
}

watch([keyword, statusFilter, formatFilter], () => { if (filteredDatasets.value.length && !filteredDatasets.value.some(item => item.id === selectedId.value)) selectedId.value = filteredDatasets.value[0].id })
</script>

<template>
  <div class="dataset-page">
    <header class="dataset-header"><div><div class="dataset-title-row"><h1>数据集管理</h1><span class="demo-badge"><span class="live-dot" />本地演示模式</span></div><p>管理检测样本、数据格式和模型训练数据</p></div><button type="button" class="primary-button" @click="showCreateDialog = true"><el-icon><Plus /></el-icon>新增数据集</button></header>
    <section class="dataset-stats"><article><span class="stat-icon stat-icon--cyan"><el-icon><Files /></el-icon></span><div><strong>{{ datasets.length }}</strong><span>数据集总数</span></div></article><article><span class="stat-icon stat-icon--green"><el-icon><Check /></el-icon></span><div><strong>{{ readyCount }}</strong><span>可用数据集</span></div></article><article><span class="stat-icon stat-icon--purple"><el-icon><DataAnalysis /></el-icon></span><div><strong>{{ imageCount.toLocaleString() }}</strong><span>图片总量</span></div></article><article><span class="stat-icon stat-icon--pink"><el-icon><Warning /></el-icon></span><div><strong>{{ archivedCount }}</strong><span>已归档</span></div></article></section>

    <section class="dataset-workspace glass-panel"><div class="dataset-toolbar"><div class="search-box"><el-icon><Search /></el-icon><input v-model="keyword" type="search" placeholder="搜索数据集名称、路径或说明" /></div><div class="filter-box"><select v-model="statusFilter"><option value="">全部状态</option><option v-for="item in statusOptions" :key="item.value" :value="item.value">{{ item.label }}</option></select></div><div class="filter-box"><select v-model="formatFilter"><option value="">全部格式</option><option v-for="item in formatOptions" :key="item" :value="item">{{ item }}</option></select></div><button v-if="hasFilters" type="button" class="clear-filter" @click="clearFilters"><el-icon><Close /></el-icon>清除筛选</button></div>
      <div class="dataset-content"><div class="dataset-list-pane"><div class="list-heading"><span>数据集列表 · {{ filteredDatasets.length }}</span><span>按最近更新排序</span></div><div v-if="filteredDatasets.length" class="dataset-list"><button v-for="dataset in filteredDatasets" :key="dataset.id" type="button" class="dataset-item" :class="{ 'is-selected': dataset.id === selectedId }" @click="selectDataset(dataset)"><span class="dataset-icon"><el-icon><Files /></el-icon></span><span class="dataset-copy"><strong>{{ dataset.name }}</strong><small>{{ dataset.format }} · {{ dataset.imageCount.toLocaleString() }} 张图片 · {{ dataset.size }}</small><small>{{ dataset.classCount }} 个类别 · {{ dataset.updatedAt }}</small></span><span class="dataset-item-end"><span class="status-chip" :class="statusClass(dataset.status)">{{ statusLabel(dataset.status) }}</span><el-icon><Setting /></el-icon></span></button></div><div v-else class="empty-state"><el-icon><Search /></el-icon><strong>没有匹配的数据集</strong><button type="button" @click="clearFilters">清除筛选</button></div></div>
        <div v-if="selectedDataset" class="dataset-detail"><div class="detail-heading"><div><div class="detail-title-row"><h2>{{ selectedDataset.name }}</h2><span class="status-chip" :class="statusClass(selectedDataset.status)">{{ statusLabel(selectedDataset.status) }}</span></div><p>{{ selectedDataset.description }}</p></div><button v-if="selectedDataset.status !== 'archived'" type="button" class="archive-button" title="归档数据集" @click="archiveDataset"><el-icon><Files /></el-icon>归档</button></div><div class="detail-actions"><button type="button" class="secondary-action" :disabled="selectedDataset.status === 'archived' || isScanning" @click="simulateScan"><el-icon><FolderOpened /></el-icon>{{ isScanning ? '正在扫描…' : '扫描本地数据' }}</button><button type="button" class="validate-action" :disabled="selectedDataset.status === 'archived' || isValidating" @click="simulateValidation"><el-icon><Check /></el-icon>{{ isValidating ? '正在校验…' : '开始校验' }}</button></div><div class="dataset-meta-grid"><div><span>数据格式</span><strong>{{ selectedDataset.format }} {{ selectedDataset.version }}</strong></div><div><span>图片数量</span><strong>{{ selectedDataset.imageCount.toLocaleString() }}</strong></div><div><span>类别数量</span><strong>{{ selectedDataset.classCount }}</strong></div><div><span>数据大小</span><strong>{{ selectedDataset.size }}</strong></div></div><section class="detail-section"><div class="section-title"><div><h3>路径信息</h3><p>本地演示路径，不会访问服务器文件</p></div></div><div class="path-list"><div><span>数据目录</span><strong>{{ selectedDataset.path }}</strong></div><div><span>配置文件</span><strong>{{ selectedDataset.yamlPath || '未配置' }}</strong></div></div></section><section class="detail-section"><div class="section-title"><div><h3>数据统计</h3><p>训练、验证和测试样本分布</p></div></div><div class="distribution"><div><span>训练集</span><strong>{{ selectedDataset.statistics.train.toLocaleString() }}</strong><i><em :style="{ width: `${selectedDataset.imageCount ? selectedDataset.statistics.train / selectedDataset.imageCount * 100 : 0}%` }" /></i></div><div><span>验证集</span><strong>{{ selectedDataset.statistics.validation.toLocaleString() }}</strong><i><em :style="{ width: `${selectedDataset.imageCount ? selectedDataset.statistics.validation / selectedDataset.imageCount * 100 : 0}%` }" /></i></div><div><span>测试集</span><strong>{{ selectedDataset.statistics.test.toLocaleString() }}</strong><i><em :style="{ width: `${selectedDataset.imageCount ? selectedDataset.statistics.test / selectedDataset.imageCount * 100 : 0}%` }" /></i></div></div></section><section class="detail-section"><div class="section-title"><div><h3>类别标签</h3><p>{{ selectedDataset.classes.length }} 个类别</p></div></div><div class="tag-list"><span v-for="item in selectedDataset.classes" :key="item">{{ item }}</span><span v-if="!selectedDataset.classes.length" class="muted-tag">扫描后生成类别</span></div></section><section class="detail-section"><div class="section-title"><div><h3>校验结果</h3><p>{{ selectedDataset.validation.checkedAt }}</p></div><span class="validation-chip" :class="validationClass(selectedDataset.validation.status)">{{ selectedDataset.validation.status === 'passed' ? '校验通过' : selectedDataset.validation.status === 'warning' ? '存在警告' : selectedDataset.validation.status === 'validating' ? '校验中' : '未校验' }}</span></div><div v-if="selectedDataset.validation.errors.length || selectedDataset.validation.warnings.length" class="validation-messages"><p v-for="item in selectedDataset.validation.errors" :key="item" class="error-message"><el-icon><Warning /></el-icon>{{ item }}</p><p v-for="item in selectedDataset.validation.warnings" :key="item" class="warning-message"><el-icon><Warning /></el-icon>{{ item }}</p></div><div v-else class="passed-message"><el-icon><Check /></el-icon>当前数据集没有校验错误或警告</div></section><section class="detail-section"><div class="section-title"><div><h3>关联检测场景</h3><p>选择数据集适用的检测流程</p></div></div><div class="scene-list"><button v-for="scene in sceneOptions" :key="scene" type="button" class="scene-button" :class="{ 'is-bound': selectedDataset.scenes.includes(scene) }" :disabled="selectedDataset.status === 'archived'" @click="toggleScene(scene)"><span>{{ scene }}</span><el-icon><Check v-if="selectedDataset.scenes.includes(scene)" /><Plus v-else /></el-icon></button></div></section></div><div v-else class="detail-empty"><div><el-icon><Files /></el-icon></div><strong>选择一个数据集查看详情</strong><p>数据统计、校验结果和场景绑定信息会显示在这里</p></div></div>
    </section>

    <div v-if="showCreateDialog" class="dialog-backdrop" @click.self="showCreateDialog = false"><section class="dataset-dialog" role="dialog" aria-modal="true" aria-labelledby="dataset-dialog-title"><header class="dialog-header"><div><span>本地数据管理</span><h2 id="dataset-dialog-title">新增数据集</h2></div><button type="button" class="close-button" aria-label="关闭" @click="showCreateDialog = false"><el-icon><Close /></el-icon></button></header><label>数据集名称<input v-model="newName" type="text" placeholder="例如：AOI-Training-2026" /></label><label>数据集说明<textarea v-model="newDescription" rows="3" placeholder="描述数据集用途和来源" /></label><div class="form-grid"><label>数据格式<select v-model="newFormat"><option v-for="item in formatOptions" :key="item">{{ item }}</option></select></label><label>版本号<input v-model="newVersion" type="text" /></label></div><label>选择本地文件或文件夹<input type="file" multiple webkitdirectory directory @change="handleFiles" /><small>仅保存文件名、数量和大小，不上传文件内容</small></label><label>关联场景<select v-model="newScene"><option v-for="item in sceneOptions" :key="item">{{ item }}</option></select></label><button type="button" class="primary-button submit-button" :disabled="!newName.trim()" @click="createDataset"><el-icon><Plus /></el-icon>保存数据集</button></section></div>
  </div>
</template>

<style scoped>
:global(*) { box-sizing: border-box; }
.dataset-page { display: flex; flex-direction: column; gap: 18px; height: 100%; min-height: 0; overflow: hidden; padding: clamp(24px, 3vw, 42px) clamp(22px, 4vw, 70px) 28px; color: #f2ebff; }
.dataset-header { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; flex: 0 0 auto; }
.dataset-title-row { display: none; }
.detail-title-row { display: flex; align-items: center; flex-wrap: wrap; gap: 13px; }
.dataset-header h1 { margin: 0; color: #fff6ff; font-family: Georgia, serif; font-size: clamp(31px, 3.1vw, 45px); font-weight: 500; line-height: 1.1; }
.dataset-header p { margin: 0; color: #e8dcf7; font-size: 14px; }
.demo-badge { display: inline-flex; align-items: center; gap: 7px; padding: 6px 10px; border: 1px solid rgba(123, 232, 237, .32); border-radius: 999px; background: rgba(42, 190, 205, .1); color: #a4f4f0; font-size: 12px; }
.live-dot { width: 7px; height: 7px; border-radius: 50%; background: #63e9df; box-shadow: 0 0 12px #63e9df; }
.primary-button, .validate-action { display: inline-flex; align-items: center; justify-content: center; gap: 7px; min-height: 37px; padding: 0 13px; border: 1px solid rgba(102, 232, 231, .56); border-radius: 8px; background: linear-gradient(110deg, rgba(59, 197, 207, .7), rgba(211, 73, 163, .62)); color: #efffff; cursor: pointer; font-size: 12px; font-weight: 650; }
.primary-button:hover:not(:disabled), .validate-action:hover:not(:disabled) { border-color: #b7ffff; box-shadow: 0 0 20px rgba(83, 220, 222, .16); }
.primary-button:disabled, .validate-action:disabled, .secondary-action:disabled { cursor: not-allowed; opacity: .45; }
.dataset-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; flex: 0 0 auto; }
.dataset-stats article { display: flex; align-items: center; gap: 12px; padding: 14px; border: 1px solid rgba(215, 160, 243, .22); border-radius: 11px; background: rgba(25, 20, 68, .47); backdrop-filter: blur(10px); }
.stat-icon { display: grid; flex: 0 0 auto; place-items: center; width: 36px; height: 36px; border-radius: 10px; }
.stat-icon--cyan { background: rgba(97, 210, 217, .18); color: #8eeef0; }.stat-icon--green { background: rgba(119, 205, 176, .18); color: #8de5ca; }.stat-icon--purple { background: rgba(162, 133, 216, .18); color: #cbb2ff; }.stat-icon--pink { background: rgba(228, 129, 190, .18); color: #ffa4d7; }
.dataset-stats article div { display: grid; gap: 4px; }.dataset-stats strong { color: #fff5ff; font-size: 21px; }.dataset-stats article div span { color: #bcaed0; font-size: 11px; }
.glass-panel { border: 1px solid rgba(215, 160, 243, .25); border-radius: 14px; background: rgba(25, 20, 68, .49); box-shadow: 0 12px 35px rgba(8, 3, 27, .17); backdrop-filter: blur(12px); }
.dataset-workspace { display: flex; flex: 1 1 auto; flex-direction: column; min-height: 0; overflow: hidden; }
.dataset-toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; padding: 14px; border-bottom: 1px solid rgba(215, 160, 243, .18); }.search-box, .filter-box { display: flex; align-items: center; gap: 7px; min-height: 35px; padding: 0 10px; border: 1px solid rgba(185, 157, 224, .25); border-radius: 8px; background: rgba(8, 10, 40, .3); color: #93e8e9; }.search-box { flex: 1 1 300px; }.search-box input, .filter-box select { width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; color: #f1e8f9; font-size: 12px; }.search-box input::placeholder { color: #9c8fae; }.filter-box { flex: 0 1 145px; }.filter-box select option { background: #211b4f; color: #fff; }.clear-filter { display: inline-flex; align-items: center; gap: 6px; min-height: 32px; margin-left: auto; padding: 0 10px; border: 1px solid rgba(185, 157, 224, .3); border-radius: 8px; background: rgba(255,255,255,.06); color: #d7c9e8; cursor: pointer; font-size: 11px; }
.dataset-content { display: grid; grid-template-columns: minmax(275px, .85fr) minmax(0, 1.7fr); flex: 1 1 auto; min-height: 0; }.dataset-list-pane { display: flex; flex-direction: column; min-width: 0; min-height: 0; padding: 15px; border-right: 1px solid rgba(215, 160, 243, .18); }.list-heading { display: flex; justify-content: space-between; gap: 10px; margin-bottom: 10px; color: #cbbddd; font-size: 11px; }.list-heading span:last-child { color: #907fa8; }.dataset-list { display: flex; flex-direction: column; gap: 7px; min-height: 0; overflow-y: auto; padding-right: 3px; scrollbar-color: rgba(142, 228, 232, .7) transparent; scrollbar-width: thin; }.dataset-list::-webkit-scrollbar, .dataset-detail::-webkit-scrollbar { width: 8px; }.dataset-list::-webkit-scrollbar-track, .dataset-detail::-webkit-scrollbar-track { background: transparent; border-radius: 999px; }.dataset-list::-webkit-scrollbar-thumb, .dataset-detail::-webkit-scrollbar-thumb { border: 2px solid transparent; border-radius: 999px; background: rgba(142,228,232,.7); background-clip: padding-box; }
.dataset-item { display: grid; grid-template-columns: 34px minmax(0, 1fr) auto; align-items: center; gap: 9px; min-height: 75px; padding: 10px; border: 1px solid transparent; border-radius: 9px; background: rgba(8, 10, 40, .24); color: #f0e7f8; cursor: pointer; text-align: left; }.dataset-item:hover { border-color: rgba(115, 224, 229, .3); background: rgba(71, 187, 207, .1); }.dataset-item.is-selected { border-color: rgba(113, 233, 231, .45); background: rgba(70, 200, 211, .14); box-shadow: inset 3px 0 0 #71e5e5; }.dataset-icon { display: grid; place-items: center; width: 34px; height: 34px; border-radius: 9px; background: rgba(209, 80, 176, .15); color: #f18bd0; }.dataset-copy { display: grid; min-width: 0; gap: 4px; }.dataset-copy strong { overflow: hidden; color: #f4eaff; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }.dataset-copy small { overflow: hidden; color: #a99abd; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }.dataset-item-end { display: grid; justify-items: end; gap: 7px; color: #9f91b3; }.status-chip, .validation-chip { display: inline-flex; align-items: center; min-height: 21px; padding: 0 7px; border-radius: 999px; font-size: 10px; white-space: nowrap; }.dataset-status--ready { background: rgba(78,178,151,.14); color: #8ee5d0; }.dataset-status--validating { background: rgba(81,177,204,.15); color: #8fe9ef; }.dataset-status--warning { background: rgba(234,171,78,.15); color: #ffd18d; }.dataset-status--invalid { background: rgba(218,113,126,.15); color: #ffacba; }.dataset-status--archived { background: rgba(126,113,145,.14); color: #c0b4ce; }.empty-state, .detail-empty { display: grid; place-items: center; align-content: center; min-height: 260px; color: #a99abd; text-align: center; }.empty-state strong, .detail-empty strong { margin-top: 10px; color: #f0e7f8; font-size: 13px; }.empty-state button { margin-top: 12px; border: 0; background: transparent; color: #93eff0; cursor: pointer; font-size: 11px; }
.dataset-detail { min-width: 0; min-height: 0; overflow-y: auto; padding: 22px 25px 28px; }.detail-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; }.detail-title-row h2 { margin: 0; color: #fff5ff; font-size: 21px; }.detail-heading p { margin: 8px 0 0; color: #bbaecf; font-size: 12px; line-height: 1.6; }.archive-button, .secondary-action { display: inline-flex; align-items: center; gap: 6px; min-height: 30px; padding: 0 9px; border: 1px solid rgba(240,119,198,.35); border-radius: 7px; background: rgba(218,75,169,.12); color: #f4a8d5; cursor: pointer; font-size: 11px; }.secondary-action { border-color: rgba(185,157,224,.3); background: rgba(255,255,255,.06); color: #d7c9e8; }.archive-button:hover, .secondary-action:hover:not(:disabled) { border-color: #ff9ed8; color: #ffd2eb; }.detail-actions { display: flex; gap: 8px; margin-top: 18px; }.validate-action { min-height: 32px; margin: 0; }.detail-actions .secondary-action { min-height: 32px; }.dataset-meta-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 18px; }.dataset-meta-grid div { display: grid; gap: 5px; padding: 11px; border: 1px solid rgba(151,221,229,.16); border-radius: 8px; background: rgba(47,192,204,.07); }.dataset-meta-grid span { color: #a99cba; font-size: 10px; }.dataset-meta-grid strong { overflow: hidden; color: #f8eaff; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.detail-section { margin-top: 22px; }.section-title { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 10px; }.section-title h3 { margin: 0; color: #f4eaff; font-size: 14px; }.section-title p { margin: 4px 0 0; color: #9f91b3; font-size: 10px; }.path-list { display: grid; gap: 7px; }.path-list div { display: flex; justify-content: space-between; gap: 12px; padding: 10px; border: 1px solid rgba(185,157,224,.17); border-radius: 7px; background: rgba(8,10,40,.25); }.path-list span { color: #a99abd; font-size: 10px; }.path-list strong { overflow: hidden; color: #e7dff1; font-family: monospace; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }.distribution { display: grid; grid-template-columns: repeat(3, 1fr); gap: 9px; }.distribution div { display: grid; gap: 6px; padding: 11px; border: 1px solid rgba(185,157,224,.17); border-radius: 7px; background: rgba(8,10,40,.25); }.distribution span { color: #a99abd; font-size: 10px; }.distribution strong { color: #f5eaff; font-size: 16px; }.distribution i { display: block; height: 4px; overflow: hidden; border-radius: 999px; background: rgba(255,255,255,.12); }.distribution em { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #6fe4e3, #e36ab9); }.tag-list, .scene-list { display: flex; flex-wrap: wrap; gap: 7px; }.tag-list span { padding: 6px 9px; border: 1px solid rgba(142,228,232,.25); border-radius: 999px; background: rgba(47,192,204,.08); color: #a4f4f0; font-size: 10px; }.tag-list .muted-tag { border-color: rgba(185,157,224,.22); background: rgba(255,255,255,.05); color: #9f91b3; }.validation-chip { background: rgba(78,178,151,.14); color: #8ee5d0; }.validation-status--warning { background: rgba(234,171,78,.15); color: #ffd18d; }.validation-status--validating { background: rgba(81,177,204,.15); color: #8fe9ef; }.validation-messages { display: grid; gap: 7px; }.validation-messages p, .passed-message { display: flex; align-items: center; gap: 7px; margin: 0; padding: 10px; border-radius: 7px; font-size: 11px; }.warning-message { background: rgba(234,171,78,.1); color: #ffd18d; }.error-message { background: rgba(218,113,126,.12); color: #ffacba; }.passed-message { background: rgba(78,178,151,.1); color: #8ee5d0; }.scene-button { display: inline-flex; align-items: center; gap: 7px; min-height: 31px; padding: 0 10px; border: 1px solid rgba(185,157,224,.27); border-radius: 7px; background: rgba(255,255,255,.05); color: #c8bad8; cursor: pointer; font-size: 10px; }.scene-button.is-bound { border-color: rgba(142,228,232,.4); background: rgba(47,192,204,.1); color: #a4f4f0; }.scene-button:disabled { cursor: not-allowed; opacity: .5; }
.detail-empty { min-height: 500px; }.detail-empty div { display: grid; place-items: center; width: 55px; height: 55px; border-radius: 15px; background: rgba(209,80,176,.13); color: #f18bd0; }.detail-empty p { margin: 6px 0; color: #a99abd; font-size: 11px; }.dialog-backdrop { position: fixed; z-index: 50; inset: 0; display: grid; place-items: center; padding: 20px; background: rgba(5,4,25,.56); backdrop-filter: blur(6px); }.dataset-dialog { width: min(520px, 100%); max-height: 90vh; overflow-y: auto; padding: 23px; border: 1px solid rgba(215,160,243,.38); border-radius: 14px; background: #211b4f; box-shadow: 0 20px 70px rgba(4,2,21,.42); }.dialog-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; margin-bottom: 17px; }.dialog-header span { color: #b7a9ca; font-size: 10px; }.dialog-header h2 { margin: 6px 0 0; color: #fff5ff; font-size: 19px; }.close-button { display: grid; place-items: center; width: 31px; height: 31px; border: 0; border-radius: 7px; background: rgba(255,255,255,.08); color: #cdbddd; cursor: pointer; }.dataset-dialog > label, .form-grid label { display: grid; gap: 7px; margin-top: 13px; color: #c8bad8; font-size: 11px; }.dataset-dialog input, .dataset-dialog textarea, .dataset-dialog select { width: 100%; min-height: 38px; padding: 0 10px; border: 1px solid rgba(183,153,218,.25); border-radius: 8px; outline: 0; background: rgba(8,10,40,.34); color: #f1e8f9; font: inherit; font-size: 12px; }.dataset-dialog textarea { min-height: 75px; padding-block: 9px; resize: vertical; }.dataset-dialog input[type=file] { padding: 9px; }.dataset-dialog small { color: #9f91b3; font-size: 10px; }.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }.submit-button { width: 100%; margin-top: 20px; }
@media (max-width: 1000px) { .dataset-stats { grid-template-columns: repeat(2, 1fr); }.dataset-content { grid-template-columns: minmax(240px,.9fr) minmax(0,1.5fr); }.dataset-meta-grid { grid-template-columns: repeat(2,1fr); } }
@media (max-width: 760px) { .dataset-page { overflow-y: auto; padding: 20px 14px 24px; }.dataset-header { align-items: flex-start; }.dataset-header h1 { font-size: 35px; }.dataset-workspace { min-height: 820px; overflow: visible; }.dataset-content { display: flex; flex-direction: column; overflow: visible; }.dataset-list-pane { flex: 0 0 300px; border-right: 0; border-bottom: 1px solid rgba(215,160,243,.18); }.dataset-detail { overflow: visible; padding: 21px 15px 28px; }.dataset-toolbar { align-items: stretch; }.search-box { flex-basis: 100%; }.filter-box { flex: 1 1 40%; }.clear-filter { margin-left: 0; }.detail-heading { flex-direction: column; }.detail-actions { flex-wrap: wrap; }.dataset-meta-grid, .distribution, .form-grid { grid-template-columns: 1fr; } }
</style>
