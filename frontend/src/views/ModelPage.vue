<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  ArrowRight,
  Check,
  Close,
  Cpu,
  Document,
  Download,
  Files,
  Plus,
  Search,
  Setting,
  Switch,
  Warning,
} from '@element-plus/icons-vue'
import { createModelId, createVersionId, readModelState, saveModelState } from '../data/modelDemo'

const Archive = Files

const statusOptions = [
  { value: 'active', label: '使用中' },
  { value: 'draft', label: '草稿' },
  { value: 'archived', label: '已归档' },
]
const categoryOptions = ['缺陷检测', '焊点分析', '装配检测', '表面分类']
const versionStatusOptions = [
  { value: 'ready', label: '可用' },
  { value: 'testing', label: '测试中' },
  { value: 'archived', label: '已归档' },
]

const models = ref([])
const keyword = ref('')
const statusFilter = ref('')
const categoryFilter = ref('')
const selectedModelId = ref('')
const showModelDialog = ref(false)
const showVersionDialog = ref(false)
const newModelName = ref('')
const newModelDescription = ref('')
const newModelArchitecture = ref('YOLOv8')
const newModelCategory = ref('缺陷检测')
const newVersion = ref('')
const newVersionNotes = ref('')
const newVersionStatus = ref('testing')
const newVersionFile = ref(null)

function loadModels() {
  models.value = readModelState()
  if (!selectedModelId.value && models.value[0]) selectedModelId.value = models.value[0].id
}

onMounted(() => {
  loadModels()
  window.addEventListener('storage', loadModels)
})
onBeforeUnmount(() => window.removeEventListener('storage', loadModels))

const filteredModels = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  return models.value.filter(model => {
    const searchable = `${model.name} ${model.description} ${model.architecture} ${model.category}`.toLowerCase()
    return (!query || searchable.includes(query))
      && (!statusFilter.value || model.status === statusFilter.value)
      && (!categoryFilter.value || model.category === categoryFilter.value)
  })
})
const selectedModel = computed(() => models.value.find(model => model.id === selectedModelId.value) || null)
const activeVersionCount = computed(() => models.value.reduce((total, model) => total + model.versions.filter(version => version.status !== 'archived').length, 0))
const defaultModelCount = computed(() => models.value.filter(model => model.status !== 'archived' && model.defaultVersion).length)
const archivedCount = computed(() => models.value.filter(model => model.status === 'archived').length)
const hasFilters = computed(() => Boolean(keyword.value || statusFilter.value || categoryFilter.value))

function statusLabel(value) { return statusOptions.find(item => item.value === value)?.label || value }
function versionStatusLabel(value) { return versionStatusOptions.find(item => item.value === value)?.label || value }
function statusClass(value) { return `model-status--${value}` }
function versionStatusClass(value) { return `version-status--${value}` }
function clearFilters() { keyword.value = ''; statusFilter.value = ''; categoryFilter.value = '' }
function selectModel(model) { selectedModelId.value = model.id }
function persist() { saveModelState(models.value) }
function resetModelForm() { newModelName.value = ''; newModelDescription.value = ''; newModelArchitecture.value = 'YOLOv8'; newModelCategory.value = '缺陷检测' }
function resetVersionForm() { newVersion.value = ''; newVersionNotes.value = ''; newVersionStatus.value = 'testing'; newVersionFile.value = null }

function createModel() {
  if (!newModelName.value.trim()) return
  const model = {
    id: createModelId(), name: newModelName.value.trim(), description: newModelDescription.value.trim() || '本地演示模型', architecture: newModelArchitecture.value, category: newModelCategory.value, status: 'draft', defaultVersion: '', versions: [], scenes: [], updatedAt: '刚刚',
  }
  models.value = [model, ...models.value]
  selectedModelId.value = model.id
  showModelDialog.value = false
  resetModelForm()
  persist()
}

function handleVersionFile(event) { newVersionFile.value = event.target.files[0] || null }
function createVersion() {
  if (!selectedModel.value || !newVersion.value.trim()) return
  const version = { id: createVersionId(), version: newVersion.value.trim(), fileName: newVersionFile.value?.name || '本地演示模型文件', notes: newVersionNotes.value.trim() || '本地新增版本', status: newVersionStatus.value, isDefault: false, createdAt: '刚刚' }
  const target = models.value.find(model => model.id === selectedModel.value.id)
  target.versions = [version, ...target.versions]
  if (!target.defaultVersion && version.status !== 'archived') { version.isDefault = true; target.defaultVersion = version.version }
  target.updatedAt = '刚刚'
  showVersionDialog.value = false
  resetVersionForm()
  persist()
}

function setDefaultVersion(version) {
  if (!selectedModel.value || selectedModel.value.status === 'archived' || version.status === 'archived') return
  const target = models.value.find(model => model.id === selectedModel.value.id)
  target.versions.forEach(item => { item.isDefault = item.id === version.id })
  target.defaultVersion = version.version
  target.status = target.status === 'draft' ? 'active' : target.status
  target.updatedAt = '刚刚'
  persist()
}

function archiveModel() {
  if (!selectedModel.value || selectedModel.value.status === 'archived') return
  const target = models.value.find(model => model.id === selectedModel.value.id)
  target.status = 'archived'
  target.versions.forEach(version => { version.isDefault = false })
  target.updatedAt = '刚刚'
  persist()
}

function toggleScene(sceneName) {
  if (!selectedModel.value || selectedModel.value.status === 'archived') return
  const target = models.value.find(model => model.id === selectedModel.value.id)
  target.scenes = target.scenes.includes(sceneName) ? target.scenes.filter(item => item !== sceneName) : [...target.scenes, sceneName]
  target.updatedAt = '刚刚'
  persist()
}

watch([keyword, statusFilter, categoryFilter], () => {
  if (filteredModels.value.length && !filteredModels.value.some(model => model.id === selectedModelId.value)) selectedModelId.value = filteredModels.value[0].id
})
</script>

<template>
  <div class="model-page">
    <header class="model-header">
      <div><div class="model-title-row"><h1>模型管理</h1><span class="local-badge"><span class="local-dot" />本地演示模式</span></div><p>管理检测模型、版本和场景绑定关系</p></div>
      <button type="button" class="primary-button" @click="showModelDialog = true"><el-icon><Plus /></el-icon>新增模型</button>
    </header>

    <section class="model-stat-grid"><article><span class="model-stat-icon model-stat-icon--cyan"><el-icon><Cpu /></el-icon></span><div><strong>{{ models.length }}</strong><span>模型总数</span></div></article><article><span class="model-stat-icon model-stat-icon--green"><el-icon><Check /></el-icon></span><div><strong>{{ activeVersionCount }}</strong><span>可用版本</span></div></article><article><span class="model-stat-icon model-stat-icon--purple"><el-icon><Switch /></el-icon></span><div><strong>{{ defaultModelCount }}</strong><span>默认模型</span></div></article><article><span class="model-stat-icon model-stat-icon--pink"><el-icon><Files /></el-icon></span><div><strong>{{ archivedCount }}</strong><span>已归档</span></div></article></section>

    <section class="model-workspace glass-panel">
      <div class="model-toolbar"><div class="model-search"><el-icon><Search /></el-icon><input v-model="keyword" type="search" placeholder="搜索模型名称、架构或说明" /></div><div class="model-filter"><select v-model="statusFilter"><option value="">全部状态</option><option v-for="item in statusOptions" :key="item.value" :value="item.value">{{ item.label }}</option></select></div><div class="model-filter"><select v-model="categoryFilter"><option value="">全部类别</option><option v-for="item in categoryOptions" :key="item" :value="item">{{ item }}</option></select></div><button v-if="hasFilters" type="button" class="clear-filter" @click="clearFilters"><el-icon><Close /></el-icon>清除筛选</button></div>
      <div class="model-content">
        <div class="model-list-pane"><div class="model-list-heading"><span>模型列表 · {{ filteredModels.length }}</span><span>按最近更新排序</span></div><div v-if="filteredModels.length" class="model-list"><button v-for="model in filteredModels" :key="model.id" type="button" class="model-list-item" :class="{ 'is-selected': model.id === selectedModelId }" @click="selectModel(model)"><span class="model-logo"><el-icon><Cpu /></el-icon></span><span class="model-list-copy"><strong>{{ model.name }}</strong><small>{{ model.architecture }} · {{ model.category }}</small><small>{{ model.versions.length }} 个版本 · {{ model.updatedAt }}</small></span><span class="model-list-end"><span class="status-chip" :class="statusClass(model.status)">{{ statusLabel(model.status) }}</span><el-icon><ArrowRight /></el-icon></span></button></div><div v-else class="model-empty"><el-icon><Search /></el-icon><strong>没有匹配的模型</strong><button type="button" @click="clearFilters">清除筛选</button></div></div>

        <div v-if="selectedModel" class="model-detail-pane"><div class="detail-heading"><div><div class="detail-name-row"><h2>{{ selectedModel.name }}</h2><span class="status-chip" :class="statusClass(selectedModel.status)">{{ statusLabel(selectedModel.status) }}</span></div><p>{{ selectedModel.description }}</p></div><button v-if="selectedModel.status !== 'archived'" type="button" class="archive-button" title="归档模型" @click="archiveModel"><el-icon><Archive /></el-icon><span>归档</span></button></div><div class="model-meta-grid"><div><span>架构</span><strong>{{ selectedModel.architecture }}</strong></div><div><span>模型类别</span><strong>{{ selectedModel.category }}</strong></div><div><span>默认版本</span><strong>{{ selectedModel.defaultVersion || '未设置' }}</strong></div><div><span>最近更新</span><strong>{{ selectedModel.updatedAt }}</strong></div></div><section class="detail-section"><div class="section-heading"><div><h3>版本记录</h3><p>切换版本会更新本地默认模型状态</p></div><button type="button" class="small-action" :disabled="selectedModel.status === 'archived'" @click="showVersionDialog = true"><el-icon><Plus /></el-icon>新增版本</button></div><div class="version-list"><div v-for="version in selectedModel.versions" :key="version.id" class="version-item" :class="{ 'is-default': version.isDefault }"><div class="version-icon"><el-icon><Document /></el-icon></div><div class="version-copy"><div><strong>{{ version.version }}</strong><span class="version-chip" :class="versionStatusClass(version.status)">{{ versionStatusLabel(version.status) }}</span><span v-if="version.isDefault" class="default-chip">默认</span></div><small>{{ version.fileName }}</small><p>{{ version.notes }} · {{ version.createdAt }}</p></div><button v-if="!version.isDefault && version.status !== 'archived' && selectedModel.status !== 'archived'" type="button" class="version-default-button" @click="setDefaultVersion(version)">设为默认</button><el-icon v-else-if="version.isDefault" class="default-check"><Check /></el-icon></div><div v-if="!selectedModel.versions.length" class="version-empty"><el-icon><Document /></el-icon>还没有版本，请先新增一个演示版本。</div></div></section><section class="detail-section"><div class="section-heading"><div><h3>关联检测场景</h3><p>选择该模型可用于哪些检测流程</p></div></div><div class="scene-binding-list"><button v-for="scene in ['表面贴装检测', '焊点质量检测', '元件装配检测']" :key="scene" type="button" class="scene-binding" :class="{ 'is-bound': selectedModel.scenes.includes(scene) }" :disabled="selectedModel.status === 'archived'" @click="toggleScene(scene)"><span>{{ scene }}</span><el-icon><Check v-if="selectedModel.scenes.includes(scene)" /><Plus v-else /></el-icon></button></div></section></div><div v-else class="model-detail-empty"><div class="detail-empty-icon"><el-icon><Cpu /></el-icon></div><strong>选择一个模型查看详情</strong><p>模型版本和场景绑定信息会显示在这里</p></div>
      </div>
    </section>

    <div v-if="showModelDialog" class="dialog-backdrop" @click.self="showModelDialog = false"><section class="model-dialog" role="dialog" aria-modal="true" aria-labelledby="new-model-title"><header class="dialog-header"><div><span>本地模型管理</span><h2 id="new-model-title">新增模型</h2></div><button type="button" class="close-dialog" aria-label="关闭" @click="showModelDialog = false"><el-icon><Close /></el-icon></button></header><label>模型名称<input v-model="newModelName" type="text" placeholder="例如：AOI-Inspect" /></label><label>模型说明<textarea v-model="newModelDescription" rows="3" placeholder="描述模型用途和适用范围" /></label><div class="dialog-grid"><label>模型架构<select v-model="newModelArchitecture"><option>YOLOv8</option><option>RT-DETR</option><option>ResNet + FPN</option><option>EfficientNet</option></select></label><label>模型类别<select v-model="newModelCategory"><option v-for="item in categoryOptions" :key="item">{{ item }}</option></select></label></div><button type="button" class="primary-button dialog-submit" :disabled="!newModelName.trim()" @click="createModel"><el-icon><Plus /></el-icon>保存模型</button></section></div>

    <div v-if="showVersionDialog" class="dialog-backdrop" @click.self="showVersionDialog = false"><section class="model-dialog" role="dialog" aria-modal="true" aria-labelledby="new-version-title"><header class="dialog-header"><div><span>{{ selectedModel?.name }}</span><h2 id="new-version-title">新增模型版本</h2></div><button type="button" class="close-dialog" aria-label="关闭" @click="showVersionDialog = false"><el-icon><Close /></el-icon></button></header><label>版本号<input v-model="newVersion" type="text" placeholder="例如：v2.5" /></label><label>模型文件<input type="file" accept=".pt,.onnx,.bin" @change="handleVersionFile" /><small class="field-help">仅保存文件名，不会上传文件内容</small></label><label>版本说明<textarea v-model="newVersionNotes" rows="3" placeholder="描述训练变化或验证结果" /></label><label>初始状态<select v-model="newVersionStatus"><option v-for="item in versionStatusOptions" :key="item.value" :value="item.value">{{ item.label }}</option></select></label><button type="button" class="primary-button dialog-submit" :disabled="!newVersion.trim()" @click="createVersion"><el-icon><Plus /></el-icon>保存版本</button></section></div>
  </div>
</template>

<style scoped>
:global(*) { box-sizing: border-box; }
.model-page { display: flex; flex-direction: column; gap: 18px; height: 100%; min-height: 0; overflow: hidden; padding: clamp(24px, 3vw, 42px) clamp(22px, 4vw, 70px) 28px; color: #392b50; }
.model-header { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; flex: 0 0 auto; }
.model-title-row { display: none; }
.detail-name-row { display: flex; align-items: center; flex-wrap: wrap; gap: 13px; }
.model-header h1 { margin: 0; color: #2b2142; font-family: Georgia, serif; font-size: clamp(32px, 3.2vw, 46px); font-weight: 500; line-height: 1.1; }
.model-header p { margin: 0; color: #766b8e; font-size: 14px; }
.local-badge { display: inline-flex; align-items: center; gap: 7px; padding: 6px 10px; border: 1px solid rgba(95, 183, 196, .32); border-radius: 999px; background: rgba(228, 250, 251, .53); color: #2d8792; font-size: 12px; }
.local-dot { width: 7px; height: 7px; border-radius: 50%; background: #55c9d0; box-shadow: 0 0 8px rgba(85, 201, 208, .7); }
.primary-button, .small-action { display: inline-flex; align-items: center; justify-content: center; gap: 7px; min-height: 36px; padding: 0 13px; border: 1px solid rgba(64, 169, 180, .5); border-radius: 8px; background: linear-gradient(110deg, rgba(76, 189, 200, .72), rgba(142, 113, 194, .68)); color: #fff; cursor: pointer; font-size: 12px; font-weight: 650; box-shadow: 0 6px 15px rgba(82, 135, 177, .13); }
.primary-button:hover:not(:disabled) { filter: brightness(1.05); box-shadow: 0 8px 20px rgba(82, 135, 177, .2); }
.primary-button:disabled, .small-action:disabled { cursor: not-allowed; opacity: .42; }
.model-stat-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; flex: 0 0 auto; }
.model-stat-grid article { display: flex; align-items: center; gap: 12px; padding: 15px; border: 1px solid rgba(153, 128, 190, .21); border-radius: 12px; background: rgba(255, 255, 255, .4); box-shadow: 0 8px 25px rgba(100, 77, 143, .07); backdrop-filter: blur(10px); }
.model-stat-icon { display: grid; flex: 0 0 auto; place-items: center; width: 36px; height: 36px; border-radius: 10px; }
.model-stat-icon--cyan { background: rgba(97, 210, 217, .18); color: #318e9c; }
.model-stat-icon--green { background: rgba(119, 205, 176, .2); color: #3b9a7c; }
.model-stat-icon--purple { background: rgba(162, 133, 216, .19); color: #8063b0; }
.model-stat-icon--pink { background: rgba(228, 129, 190, .18); color: #bb5d96; }
.model-stat-grid article div { display: grid; gap: 3px; }
.model-stat-grid strong { color: #34274f; font-size: 22px; line-height: 1; }
.model-stat-grid article div span { color: #817593; font-size: 11px; }
.glass-panel { border: 1px solid rgba(153, 128, 190, .25); border-radius: 14px; background: rgba(250, 248, 255, .43); box-shadow: 0 12px 36px rgba(86, 63, 126, .1); backdrop-filter: blur(12px); }
.model-workspace { display: flex; flex: 1 1 auto; flex-direction: column; min-height: 0; overflow: hidden; }
.model-toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; padding: 15px; border-bottom: 1px solid rgba(153, 128, 190, .18); }
.model-search, .model-filter { display: flex; align-items: center; gap: 7px; min-height: 35px; padding: 0 10px; border: 1px solid rgba(132, 112, 169, .2); border-radius: 8px; background: rgba(255, 255, 255, .46); color: #806f9a; }
.model-search { flex: 1 1 280px; }
.model-search input, .model-filter select { width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; color: #4c3b68; font-size: 12px; }
.model-search input::placeholder { color: #a197b3; }
.model-filter { flex: 0 1 150px; }
.model-filter select option, .model-dialog select option { background: #faf8ff; color: #3b2b56; }
.clear-filter { display: inline-flex; align-items: center; gap: 5px; min-height: 32px; margin-left: auto; padding: 0 10px; border: 1px solid rgba(121, 101, 164, .24); border-radius: 8px; background: rgba(255, 255, 255, .39); color: #695b83; cursor: pointer; font-size: 11px; }
.model-content { display: grid; grid-template-columns: minmax(260px, .8fr) minmax(0, 1.8fr); flex: 1 1 auto; min-height: 0; }
.model-list-pane { display: flex; flex-direction: column; min-width: 0; min-height: 0; padding: 15px; border-right: 1px solid rgba(153, 128, 190, .18); }
.model-list-heading { display: flex; justify-content: space-between; gap: 10px; margin-bottom: 10px; color: #6f6083; font-size: 11px; }
.model-list-heading span:last-child { color: #a095ac; }
.model-list { display: flex; flex-direction: column; gap: 7px; min-height: 0; overflow-y: auto; padding-right: 3px; scrollbar-color: rgba(108, 190, 200, .65) transparent; scrollbar-width: thin; }
.model-list::-webkit-scrollbar, .model-detail-pane::-webkit-scrollbar { width: 8px; }
.model-list::-webkit-scrollbar-track, .model-detail-pane::-webkit-scrollbar-track { background: transparent; border-radius: 999px; }
.model-list::-webkit-scrollbar-thumb, .model-detail-pane::-webkit-scrollbar-thumb { border: 2px solid transparent; border-radius: 999px; background: rgba(108, 190, 200, .65); background-clip: padding-box; }
.model-list-item { display: grid; grid-template-columns: 34px minmax(0, 1fr) auto; align-items: center; gap: 9px; min-height: 74px; padding: 10px; border: 1px solid transparent; border-radius: 9px; background: rgba(255, 255, 255, .32); color: #4e3d65; cursor: pointer; text-align: left; }
.model-list-item:hover { border-color: rgba(87, 181, 194, .35); background: rgba(231, 253, 254, .52); }
.model-list-item.is-selected { border-color: rgba(80, 174, 188, .5); background: rgba(222, 250, 252, .62); box-shadow: inset 3px 0 0 #64cbd0; }
.model-logo { display: grid; place-items: center; width: 34px; height: 34px; border-radius: 9px; background: rgba(123, 104, 183, .16); color: #8066ae; }
.model-list-copy { display: grid; min-width: 0; gap: 4px; }
.model-list-copy strong { overflow: hidden; color: #3e2e55; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.model-list-copy small { overflow: hidden; color: #887a9b; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }
.model-list-end { display: grid; justify-items: end; gap: 7px; color: #9888a9; }
.status-chip, .version-chip, .default-chip { display: inline-flex; align-items: center; min-height: 21px; padding: 0 7px; border-radius: 999px; font-size: 10px; white-space: nowrap; }
.model-status--active { background: rgba(78, 178, 151, .14); color: #2d9278; }
.model-status--draft { background: rgba(141, 113, 193, .15); color: #795caa; }
.model-status--archived { background: rgba(126, 113, 145, .14); color: #776b85; }
.model-empty, .model-detail-empty { display: grid; place-items: center; align-content: center; min-height: 250px; color: #8c7d9e; text-align: center; }
.model-empty strong, .model-detail-empty strong { margin-top: 10px; color: #5c4b70; font-size: 13px; }
.model-empty button { margin-top: 12px; border: 0; background: transparent; color: #378f99; cursor: pointer; font-size: 11px; }
.model-detail-pane { min-width: 0; min-height: 0; overflow-y: auto; padding: 23px 25px 28px; }
.detail-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 18px; }
.detail-name-row h2 { margin: 0; color: #35264c; font-size: 22px; font-weight: 650; }
.detail-heading p { max-width: 620px; margin: 8px 0 0; color: #7c6e8e; font-size: 12px; line-height: 1.6; }
.archive-button { display: inline-flex; align-items: center; gap: 6px; min-height: 30px; padding: 0 9px; border: 1px solid rgba(191, 106, 137, .25); border-radius: 7px; background: rgba(255, 235, 244, .37); color: #aa6487; cursor: pointer; font-size: 11px; }
.archive-button:hover { border-color: rgba(191, 106, 137, .5); background: rgba(255, 224, 239, .62); }
.model-meta-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 20px; }
.model-meta-grid div { display: grid; gap: 5px; padding: 11px; border: 1px solid rgba(132, 184, 194, .18); border-radius: 8px; background: rgba(229, 252, 253, .36); }
.model-meta-grid span { color: #8b7c99; font-size: 10px; }
.model-meta-grid strong { overflow: hidden; color: #4b385f; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.detail-section { margin-top: 23px; }
.section-heading { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 11px; }
.section-heading h3 { margin: 0; color: #503c64; font-size: 14px; }
.section-heading p { margin: 4px 0 0; color: #93869d; font-size: 10px; }
.small-action { min-height: 30px; padding-inline: 9px; font-size: 10px; }
.version-list { display: grid; gap: 7px; }
.version-item { display: grid; grid-template-columns: 30px minmax(0, 1fr) auto; align-items: center; gap: 9px; padding: 11px; border: 1px solid rgba(142, 122, 180, .16); border-radius: 8px; background: rgba(255, 255, 255, .38); }
.version-item.is-default { border-color: rgba(79, 178, 189, .35); background: rgba(230, 253, 253, .47); }
.version-icon { display: grid; place-items: center; width: 30px; height: 30px; border-radius: 7px; background: rgba(125, 100, 179, .13); color: #8066ae; }
.version-copy { display: grid; min-width: 0; gap: 4px; }
.version-copy > div { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.version-copy strong { color: #493458; font-size: 12px; }
.version-copy small, .version-copy p { overflow: hidden; margin: 0; color: #8b7c9a; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }
.version-copy p { color: #9e91a6; }
.version-status--ready { background: rgba(78, 178, 151, .14); color: #2d9278; }
.version-status--testing { background: rgba(81, 177, 204, .15); color: #2e879e; }
.version-status--archived { background: rgba(126, 113, 145, .14); color: #776b85; }
.default-chip { background: rgba(83, 190, 197, .16); color: #2f9098; }
.version-default-button { min-height: 26px; padding: 0 7px; border: 1px solid rgba(88, 176, 185, .35); border-radius: 6px; background: transparent; color: #398d96; cursor: pointer; font-size: 10px; white-space: nowrap; }
.version-default-button:hover { background: rgba(222, 251, 252, .7); }
.default-check { color: #359b91; }
.version-empty { display: flex; align-items: center; gap: 7px; padding: 18px; border: 1px dashed rgba(140, 118, 178, .28); border-radius: 8px; color: #8d7e9f; font-size: 11px; }
.scene-binding-list { display: flex; flex-wrap: wrap; gap: 8px; }
.scene-binding { display: inline-flex; align-items: center; gap: 7px; min-height: 32px; padding: 0 10px; border: 1px solid rgba(140, 118, 178, .24); border-radius: 7px; background: rgba(255, 255, 255, .35); color: #75658b; cursor: pointer; font-size: 11px; }
.scene-binding:hover:not(:disabled) { border-color: rgba(86, 181, 191, .45); color: #328c95; }
.scene-binding.is-bound { border-color: rgba(86, 181, 191, .35); background: rgba(220, 252, 252, .5); color: #328c95; }
.scene-binding:disabled { cursor: not-allowed; opacity: .56; }
.detail-empty-icon { display: grid; place-items: center; width: 56px; height: 56px; border-radius: 15px; background: rgba(126, 106, 184, .13); color: #8066ae; }
.model-detail-empty p { margin: 6px 0; color: #92859e; font-size: 11px; }
.dialog-backdrop { position: fixed; z-index: 50; inset: 0; display: grid; place-items: center; padding: 20px; background: rgba(58, 42, 87, .22); backdrop-filter: blur(5px); }
.model-dialog { width: min(480px, 100%); max-height: 90vh; overflow-y: auto; padding: 23px; border: 1px solid rgba(144, 120, 182, .3); border-radius: 14px; background: rgba(248, 245, 255, .96); box-shadow: 0 22px 65px rgba(68, 42, 111, .2); }
.dialog-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 19px; }
.dialog-header span { color: #8a7d9b; font-size: 10px; }
.dialog-header h2 { margin: 6px 0 0; color: #39294f; font-size: 19px; }
.close-dialog { display: grid; place-items: center; width: 31px; height: 31px; border: 0; border-radius: 7px; background: rgba(127, 101, 179, .1); color: #7c6c93; cursor: pointer; }
.close-dialog:hover { background: rgba(88, 182, 191, .17); color: #2e8892; }
.model-dialog > label { display: grid; gap: 7px; margin-top: 13px; color: #6e5e81; font-size: 11px; }
.model-dialog input, .model-dialog textarea, .model-dialog select { width: 100%; min-height: 38px; padding: 0 10px; border: 1px solid rgba(132, 112, 169, .2); border-radius: 8px; outline: 0; background: rgba(255, 255, 255, .65); color: #4b3860; font: inherit; font-size: 12px; }
.model-dialog textarea { min-height: 78px; padding-block: 9px; resize: vertical; }
.model-dialog input[type='file'] { padding: 9px; }
.dialog-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.dialog-grid label { display: grid; gap: 7px; margin-top: 13px; color: #6e5e81; font-size: 11px; }
.field-help { color: #978aa1; font-size: 10px; }
.dialog-submit { margin-top: 20px; }
@media (max-width: 1000px) { .model-stat-grid { grid-template-columns: repeat(2, 1fr); } .model-content { grid-template-columns: minmax(230px, .9fr) minmax(0, 1.5fr); } .model-meta-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 760px) { .model-page { overflow-y: auto; padding: 22px 15px 24px; } .model-header { align-items: flex-start; } .model-header h1 { font-size: 35px; } .model-header p { line-height: 1.6; } .model-workspace { min-height: 740px; overflow: visible; } .model-content { display: flex; flex-direction: column; overflow: visible; } .model-list-pane { flex: 0 0 300px; border-right: 0; border-bottom: 1px solid rgba(153, 128, 190, .18); } .model-detail-pane { flex: 1 1 auto; overflow: visible; padding: 21px 15px 28px; } .model-detail-empty { min-height: 220px; } .model-toolbar { align-items: stretch; } .model-search { flex-basis: 100%; } .model-filter { flex: 1 1 40%; } .clear-filter { margin-left: 0; } }
@media (max-width: 430px) { .model-stat-grid { gap: 8px; } .model-stat-grid article { padding: 11px; } .model-stat-icon { width: 31px; height: 31px; } .model-stat-grid strong { font-size: 18px; } .model-stat-grid article div span { font-size: 10px; } .model-header .primary-button { padding-inline: 9px; } .model-header .primary-button { font-size: 11px; } .detail-heading { flex-direction: column; } .model-meta-grid, .dialog-grid { grid-template-columns: 1fr; } .version-item { grid-template-columns: 30px minmax(0, 1fr); } .version-default-button { grid-column: 2; justify-self: start; } }
</style>
