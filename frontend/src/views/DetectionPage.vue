<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  Aim,
  Camera,
  Check,
  Clock,
  Close,
  Cpu,
  Document,
  Film,
  FolderOpened,
  Grid,
  Plus,
  Refresh,
  Setting,
  UploadFilled,
  VideoCamera,
} from '@element-plus/icons-vue'
import { readDetectionState, saveDetectionState } from '../data/detectionDemo'
import { getDashboardOverview } from '../api/dashboard'
import { createTask, defects, models, results, scenes as fetchScenes, task as fetchTask, versions } from '../api/inspection'

const STORAGE_KEY = 'pcbguard-detection-workbench'

const modes = [
  { id: 'single', label: '单图检测', icon: Aim, accept: 'image/*' },
  { id: 'batch', label: '批量检测', icon: Grid, accept: 'image/*' },
  { id: 'video', label: '视频检测', icon: Film, accept: 'video/*' },
  { id: 'realtime', label: '实时检测', icon: VideoCamera, accept: '' },
]

const defaultScenes = [
  { id: 'surface-mount', name: '表面贴装检测', description: '识别焊点、元件和线路板表面缺陷' },
  { id: 'solder-joint', name: '焊点质量检测', description: '重点分析虚焊、连焊和少锡问题' },
  { id: 'component-check', name: '元件装配检测', description: '检查元件缺失、偏移和方向异常' },
]

const defaultTasks = [
  { id: 'task-240718-01', name: '主板 A 面抽检', mode: 'single', scene: '表面贴装检测', status: 'completed', statusLabel: '已完成', count: 1, defects: 3, createdAt: '今天 14:32', model: 'PCB-YOLO v2.4' },
  { id: 'task-240718-02', name: '产线批量复核', mode: 'batch', scene: '焊点质量检测', status: 'completed', statusLabel: '已完成', count: 24, defects: 18, createdAt: '今天 11:08', model: 'PCB-YOLO v2.4' },
  { id: 'task-240717-03', name: '夜班样本检测', mode: 'single', scene: '元件装配检测', status: 'completed', statusLabel: '已完成', count: 1, defects: 1, createdAt: '昨天 22:16', model: 'PCB-YOLO v2.3' },
  { id: 'task-240717-04', name: '相机标定样本', mode: 'video', scene: '表面贴装检测', status: 'cancelled', statusLabel: '已取消', count: 1, defects: 0, createdAt: '昨天 16:40', model: 'PCB-YOLO v2.4' },
]

const defaultResults = [
  { id: 'defect-1', type: '少锡', confidence: 96.8, component: 'C104', recommendation: '检查焊盘温度与锡膏印刷量', x: 18, y: 24, width: 16, height: 12 },
  { id: 'defect-2', type: '元件偏移', confidence: 91.4, component: 'R208', recommendation: '复核贴片坐标和吸嘴定位', x: 56, y: 43, width: 14, height: 17 },
  { id: 'defect-3', type: '线路异常', confidence: 87.2, component: 'J12', recommendation: '检查连接器附近线路完整性', x: 71, y: 67, width: 19, height: 11 },
]

function readLocalState() {
  return readDetectionState()
}

const localState = readLocalState()
const activeMode = ref('single')
const scenes = ref(localState.scenes)
const tasks = ref(localState.tasks)
const selectedTaskId = ref(tasks.value[0]?.id || '')
const selectedFiles = ref([])
const previewUrls = ref([])
const isDragging = ref(false)
const isRunning = ref(false)
const runStatus = ref('idle')
const resultVisible = ref(false)
const showSceneDialog = ref(false)
const newSceneName = ref('')
const newSceneDescription = ref('')
const sceneId = ref(scenes.value[0]?.id || '')
const modelVersion = ref('PCB-YOLO v2.4')
const modelVersionId = ref(null)
const remoteModels = ref([])
const remoteVersions = ref([])
const apiResults = ref([])
const annotatedUrl = ref('')
const backendError = ref('')
const remoteStats = ref({ completedTasks: 0, defects: 0 })
const confidenceThreshold = ref(80)
const iouThreshold = ref(45)
const imageSize = ref('1280')
let runTimer

const activeModeInfo = computed(() => modes.find(mode => mode.id === activeMode.value) || modes[0])
const selectedScene = computed(() => scenes.value.find(scene => scene.id === sceneId.value) || scenes.value[0])
const activeResults = computed(() => resultVisible.value ? apiResults.value : [])
const completedCount = computed(() => remoteStats.value.completedTasks)
const totalDefectCount = computed(() => remoteStats.value.defects)
const canRun = computed(() => activeMode.value === 'single' && selectedFiles.value.length === 1 && Boolean(sceneId.value) && Boolean(modelVersionId.value) && !isRunning.value)
const uploadHint = computed(() => {
  if (activeMode.value === 'single') return '支持 JPG、PNG、BMP 等常见图片格式'
  if (activeMode.value === 'batch') return '一次可选择多张图片，适合批量复核样本'
  if (activeMode.value === 'video') return '支持 MP4、MOV、AVI 等常见视频格式'
  return '实时模式暂不连接摄像头，仅展示工作台布局'
})

function payloadItems(payload) {
  return Array.isArray(payload) ? payload : payload?.items || []
}

async function loadRemoteConfig() {
  try {
    const remoteScenes = payloadItems(await fetchScenes())
    if (remoteScenes.length) {
      scenes.value = remoteScenes
      sceneId.value = remoteScenes[0].id
    }

    remoteModels.value = payloadItems(await models())
    const allVersions = []
    for (const model of remoteModels.value) {
      const modelVersions = payloadItems(await versions(model.id))
      allVersions.push(...modelVersions.filter(version => version.available && version.status === 'active').map(version => ({ ...version, modelName: model.name })))
    }
    remoteVersions.value = allVersions
    const selected = allVersions.find(version => version.is_default) || allVersions[0]
    if (selected) {
      modelVersionId.value = selected.id
      modelVersion.value = `${selected.modelName} ${selected.version}`
    }
    backendError.value = ''
  } catch (error) {
    backendError.value = error.message || '无法读取后端检测配置'
  }
}

async function loadRemoteStats() {
  try {
    const overview = await getDashboardOverview()
    remoteStats.value = {
      completedTasks: Number(overview?.completed_task_count ?? overview?.task_count ?? 0),
      defects: Number(overview?.defect_count ?? 0),
    }
  } catch (error) {
    backendError.value = error.message || '无法读取后端检测统计'
  }
}

function selectModelVersion(id) {
  const selected = remoteVersions.value.find(version => String(version.id) === String(id))
  if (!selected) return
  modelVersionId.value = selected.id
  modelVersion.value = `${selected.modelName} ${selected.version}`
}

function sleep(milliseconds) {
  return new Promise(resolve => window.setTimeout(resolve, milliseconds))
}

async function waitForTask(taskId) {
  for (let attempt = 0; attempt < 180; attempt += 1) {
    const current = await fetchTask(taskId)
    if (['succeeded', 'failed', 'cancelled'].includes(current.status)) return current
    await sleep(1000)
  }
  throw new Error('检测任务等待超时')
}

function normalizeDefects(defectPayload, resultItem) {
  const width = resultItem?.width || 1
  const height = resultItem?.height || 1
  return payloadItems(defectPayload).map(defect => {
    const [x1, y1, x2, y2] = defect.bbox || [0, 0, 0, 0]
    return {
      id: defect.id,
      type: defect.class_name_cn || defect.class_name,
      confidence: Number(defect.confidence || 0) <= 1 ? Number(defect.confidence || 0) * 100 : Number(defect.confidence || 0),
      component: defect.class_name || 'PCB',
      recommendation: '请根据缺陷位置复核 PCB 样本',
      x: (x1 / width) * 100,
      y: (y1 / height) * 100,
      width: ((x2 - x1) / width) * 100,
      height: ((y2 - y1) / height) * 100,
    }
  })
}

function persist() {
  saveDetectionState({ scenes: scenes.value, tasks: tasks.value })
}

function revokePreviewUrls() {
  previewUrls.value.forEach(url => URL.revokeObjectURL(url))
  previewUrls.value = []
}

function resetFiles() {
  revokePreviewUrls()
  selectedFiles.value = []
  resultVisible.value = false
  apiResults.value = []
  annotatedUrl.value = ''
  runStatus.value = 'idle'
}

function normalizeFiles(fileList) {
  if (activeMode.value === 'realtime') return
  const files = Array.from(fileList || []).filter(file => activeMode.value === 'video' ? file.type.startsWith('video/') : file.type.startsWith('image/'))
  const nextFiles = activeMode.value === 'single' || activeMode.value === 'video' ? files.slice(0, 1) : files
  if (!nextFiles.length) return
  resetFiles()
  selectedFiles.value = nextFiles
  previewUrls.value = nextFiles.map(file => URL.createObjectURL(file))
}

function handleFileInput(event) {
  normalizeFiles(event.target.files)
  event.target.value = ''
}

function handleDrop(event) {
  isDragging.value = false
  normalizeFiles(event.dataTransfer.files)
}

function removeFile(index) {
  const removedUrl = previewUrls.value[index]
  if (removedUrl) URL.revokeObjectURL(removedUrl)
  selectedFiles.value.splice(index, 1)
  previewUrls.value.splice(index, 1)
  resultVisible.value = false
}

function setMode(mode) {
  if (activeMode.value === mode) return
  activeMode.value = mode
  resetFiles()
}

async function runDetection() {
  if (!canRun.value) return
  isRunning.value = true
  runStatus.value = 'running'
  resultVisible.value = false
  backendError.value = ''

  try {
    const formData = new FormData()
    formData.append('scene_id', String(sceneId.value))
    formData.append('model_version_id', String(modelVersionId.value))
    formData.append('files[]', selectedFiles.value[0])
    formData.append('conf_threshold', String(Number(confidenceThreshold.value) / 100))
    formData.append('iou_threshold', String(Number(iouThreshold.value) / 100))
    formData.append('image_size', String(imageSize.value))

    const created = await createTask(formData)
    const completed = await waitForTask(created.id)
    if (completed.status !== 'succeeded') {
      throw new Error(completed.failure_reason || `检测任务${completed.status}`)
    }

    const resultPayload = await results(created.id)
    const defectPayload = await defects(created.id)
    const resultItem = payloadItems(resultPayload)[0]
    annotatedUrl.value = resultItem?.annotated_url || ''
    if (annotatedUrl.value && previewUrls.value[0]) {
      URL.revokeObjectURL(previewUrls.value[0])
      previewUrls.value[0] = annotatedUrl.value
    }
    apiResults.value = normalizeDefects(defectPayload, resultItem)
    const newTask = {
      id: created.id,
      name: selectedFiles.value[0]?.name?.replace(/\.[^.]+$/, '') || 'PCB 检测任务',
      mode: 'single',
      scene: selectedScene.value?.display_name || selectedScene.value?.name || 'PCB 缺陷检测',
      status: completed.status,
      statusLabel: '已完成',
      count: 1,
      defects: apiResults.value.length,
      createdAt: '刚刚',
      model: modelVersion.value,
    }
    tasks.value = [newTask, ...tasks.value.filter(task => task.id !== newTask.id)]
    selectedTaskId.value = newTask.id
    resultVisible.value = true
    runStatus.value = 'completed'
    await loadRemoteStats()
    persist()
  } catch (error) {
    backendError.value = error.message || '检测失败，请检查后端服务'
    runStatus.value = 'idle'
  } finally {
    isRunning.value = false
  }
}

function selectTask(task) {
  selectedTaskId.value = task.id
  resultVisible.value = task.status === 'completed' && task.defects > 0
  runStatus.value = task.status === 'completed' ? 'completed' : 'idle'
}

function addScene() {
  const name = newSceneName.value.trim()
  if (!name) return
  const scene = { id: `scene-${Date.now()}`, name, description: newSceneDescription.value.trim() || '自定义检测场景' }
  scenes.value = [...scenes.value, scene]
  sceneId.value = scene.id
  newSceneName.value = ''
  newSceneDescription.value = ''
  showSceneDialog.value = false
  persist()
}

function statusClass(status) { return `status-${status}` }
function modeLabel(mode) { return modes.find(item => item.id === mode)?.label || '检测任务' }
function formatFileSize(bytes) {
  if (!bytes) return '0 KB'
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

watch([scenes, tasks], persist, { deep: true })
onMounted(loadRemoteConfig)
onMounted(loadRemoteStats)
onBeforeUnmount(() => { window.clearTimeout(runTimer); revokePreviewUrls() })
</script>

<template>
  <div class="detection-page">
    <header class="detection-header">
      <div>
        <div class="detection-title-row"><h1>检测中心</h1></div>
        <p>上传检测样本，配置模型参数并查看缺陷识别结果</p>
      </div>
      <div class="header-stats"><span><strong>{{ completedCount }}</strong> 已完成任务</span><span><strong>{{ totalDefectCount }}</strong> 累计缺陷</span></div>
    </header>

    <div class="mode-tabs" role="tablist" aria-label="检测模式">
      <button v-for="mode in modes" :key="mode.id" type="button" class="mode-tab" :class="{ 'is-active': activeMode === mode.id }" role="tab" :aria-selected="activeMode === mode.id" @click="setMode(mode.id)"><el-icon :size="17"><component :is="mode.icon" /></el-icon><span>{{ mode.label }}</span></button>
    </div>

    <div class="detection-layout">
      <section class="detection-main-column">
        <article class="surface-card preview-card">
          <div class="card-heading"><div><h2>{{ activeModeInfo.label }}</h2><p>{{ uploadHint }}</p></div><span class="step-label">01 / 样本</span></div>

          <div v-if="activeMode !== 'realtime' && !selectedFiles.length" class="drop-zone" :class="{ 'is-dragging': isDragging }" @dragenter.prevent="isDragging = true" @dragover.prevent="isDragging = true" @dragleave.prevent="isDragging = false" @drop.prevent="handleDrop">
            <input class="file-input" type="file" :accept="activeModeInfo.accept" :multiple="activeMode === 'batch'" aria-label="选择检测文件" @change="handleFileInput" />
            <div class="drop-icon"><el-icon :size="25"><UploadFilled /></el-icon></div><strong>拖拽文件到这里，或点击选择</strong><span>{{ uploadHint }}</span>
          </div>

          <div v-else-if="activeMode === 'realtime'" class="realtime-placeholder"><div class="realtime-icon"><el-icon :size="30"><Camera /></el-icon></div><strong>摄像头尚未连接</strong><span>实时检测将在后续版本接入设备流，本期仅展示工作台布局。</span><button type="button" class="secondary-button" @click="setMode('single')">返回单图检测</button></div>

          <div v-else class="file-preview-area">
            <div v-if="activeMode === 'video'" class="video-preview"><video :src="previewUrls[0]" controls muted /><div class="video-overlay"><el-icon><Film /></el-icon><span>{{ selectedFiles[0]?.name }}</span></div></div>
            <div v-else class="image-preview-grid">
              <div v-for="(file, index) in selectedFiles" :key="`${file.name}-${index}`" class="image-preview-item">
                <img :src="previewUrls[index]" :alt="file.name" />
                <div v-if="activeMode === 'single' && resultVisible && index === 0" class="defect-boxes"><span v-for="defect in activeResults" :key="defect.id" class="defect-box" :style="{ left: `${defect.x}%`, top: `${defect.y}%`, width: `${defect.width}%`, height: `${defect.height}%` }"><small>{{ defect.type }}</small></span></div>
                <button type="button" class="remove-file" :aria-label="`移除 ${file.name}`" @click="removeFile(index)"><el-icon :size="14"><Close /></el-icon></button>
                <div class="file-caption"><span>{{ file.name }}</span><small>{{ formatFileSize(file.size) }}</small></div>
              </div>
            </div>
            <button type="button" class="change-file-button" @click="$refs.filePicker.click()"><el-icon><Refresh /></el-icon>重新选择文件</button>
            <input ref="filePicker" class="file-input file-input--hidden" type="file" :accept="activeModeInfo.accept" :multiple="activeMode === 'batch'" aria-label="重新选择检测文件" @change="handleFileInput" />
          </div>
        </article>

        <article v-if="resultVisible" class="surface-card result-card">
          <div class="card-heading"><div><h2>检测结果</h2><p>查看本次检测识别结果</p></div><span class="result-status"><el-icon><Check /></el-icon>检测完成</span></div>
          <div class="result-summary"><div><strong>{{ activeResults.length }}</strong><span>发现缺陷</span></div><div><strong>{{ activeResults.filter(item => item.confidence >= 90).length }}</strong><span>高置信度</span></div><div><strong>{{ selectedScene?.name || '未选择' }}</strong><span>检测场景</span></div></div>
          <div class="result-table-wrap"><table class="result-table"><thead><tr><th>缺陷类型</th><th>置信度</th><th>关联元件</th><th>处理建议</th></tr></thead><tbody><tr v-for="defect in activeResults" :key="defect.id"><td><span class="defect-type"><span class="defect-marker" />{{ defect.type }}</span></td><td>{{ defect.confidence }}%</td><td>{{ defect.component }}</td><td>{{ defect.recommendation }}</td></tr></tbody></table></div>
        </article>
      </section>

      <aside class="detection-side-column">
        <article class="surface-card settings-card">
          <label class="field-label remote-model-selector">模型版本<div class="select-wrap"><el-icon><Cpu /></el-icon><select v-model="modelVersionId" @change="selectModelVersion($event.target.value)"><option v-for="version in remoteVersions" :key="version.id" :value="version.id">{{ version.modelName }} {{ version.version }}</option></select></div></label>
          <p v-if="backendError" class="backend-error">{{ backendError }}</p>
          <div class="card-heading card-heading--compact"><div><h2>检测配置</h2></div><span class="step-label">02 / 配置</span></div>
          <label class="field-label">检测场景<div class="select-wrap"><el-icon><FolderOpened /></el-icon><select v-model="sceneId"><option v-for="scene in scenes" :key="scene.id" :value="scene.id">{{ scene.name }}</option></select></div></label>
          <button type="button" class="manage-scene-button" @click="showSceneDialog = true"><el-icon><Setting /></el-icon>管理检测场景</button>
          <div class="field-grid"><label class="field-label"><span>置信度阈值</span><div class="range-line"><input v-model.number="confidenceThreshold" type="range" min="50" max="99" /><output>{{ confidenceThreshold }}%</output></div></label><label class="field-label"><span>IoU 阈值</span><div class="range-line"><input v-model.number="iouThreshold" type="range" min="20" max="80" /><output>{{ iouThreshold }}%</output></div></label></div>
          <label class="field-label">图片尺寸<div class="select-wrap"><el-icon><Grid /></el-icon><select v-model="imageSize"><option value="640">640 × 640</option><option value="1280">1280 × 1280</option><option value="1920">1920 × 1920</option></select></div></label>
          <button type="button" class="run-button" :disabled="!canRun" @click="runDetection"><span v-if="isRunning" class="spinner" /><el-icon v-else><Aim /></el-icon>{{ isRunning ? '正在执行检测…' : '开始检测' }}</button>
          <p v-if="runStatus === 'idle' && activeMode !== 'realtime'" class="action-hint">请先上传{{ activeMode === 'batch' ? '图片' : activeMode === 'video' ? '视频' : '一张图片' }}</p><p v-else-if="runStatus === 'completed'" class="action-hint action-hint--success"><el-icon><Check /></el-icon>检测结果已生成</p>
        </article>

        <article class="surface-card task-card">
          <div class="card-heading card-heading--compact"><div><h2>最近检测任务</h2><p>选择任务查看检测结果</p></div><el-icon class="task-heading-icon"><Clock /></el-icon></div>
          <div class="task-list"><button v-for="task in tasks" :key="task.id" type="button" class="task-item" :class="{ 'is-selected': selectedTaskId === task.id }" @click="selectTask(task)"><span class="task-icon"><el-icon><Document /></el-icon></span><span class="task-info"><strong>{{ task.name }}</strong><small>{{ modeLabel(task.mode) }} · {{ task.count }} 个文件 · {{ task.createdAt }}</small></span><span class="task-meta"><span class="task-status" :class="statusClass(task.status)">{{ task.statusLabel }}</span><small>{{ task.defects }} 个缺陷</small></span></button></div>
        </article>
      </aside>
    </div>

    <div v-if="showSceneDialog" class="dialog-backdrop" @click.self="showSceneDialog = false"><section class="scene-dialog" role="dialog" aria-modal="true" aria-labelledby="scene-dialog-title"><div class="dialog-header"><div><h2 id="scene-dialog-title">管理检测场景</h2><p>场景配置仅保存在当前浏览器中</p></div><button type="button" class="icon-button" aria-label="关闭" @click="showSceneDialog = false"><el-icon><Close /></el-icon></button></div><div class="scene-list"><div v-for="scene in scenes" :key="scene.id" class="scene-row" :class="{ 'is-current': scene.id === sceneId }"><span><strong>{{ scene.name }}</strong><small>{{ scene.description }}</small></span><button type="button" class="scene-select" @click="sceneId = scene.id; showSceneDialog = false">{{ scene.id === sceneId ? '已选择' : '选择' }}</button></div></div><div class="new-scene-form"><h3>新增检测场景</h3><label class="field-label">场景名称<input v-model="newSceneName" type="text" placeholder="例如：连接器外观检测" /></label><label class="field-label">场景说明<input v-model="newSceneDescription" type="text" placeholder="描述该场景关注的缺陷类型" /></label><button type="button" class="run-button" :disabled="!newSceneName.trim()" @click="addScene"><el-icon><Plus /></el-icon>保存场景</button></div></section></div>
  </div>
</template>

<style scoped>
:global(*) { box-sizing: border-box; }
.detection-page { display: flex; flex-direction: column; gap: 18px; height: 100%; max-height: 100%; min-height: 0; overflow: hidden; box-sizing: border-box; padding: clamp(24px, 3vw, 42px) clamp(22px, 4vw, 70px) 28px; color: #f4edff; }
.detection-header { display: flex; align-items: flex-end; justify-content: space-between; gap: 24px; flex: 0 0 auto; }
.detection-title-row { display: none; }
.detection-header h1 { margin: 0; color: #fff7ff; font-family: Georgia, serif; font-size: clamp(30px, 3vw, 44px); font-weight: 500; line-height: 1.1; }
.detection-header p { margin: 0; color: #e8dcf7; font-size: 14px; }
.demo-badge { display: inline-flex; align-items: center; gap: 7px; padding: 6px 10px; border: 1px solid rgba(123, 232, 237, .32); border-radius: 999px; background: rgba(42, 190, 205, .1); color: #a4f4f0; font-size: 12px; }
.live-dot { width: 7px; height: 7px; border-radius: 50%; background: #63e9df; box-shadow: 0 0 12px #63e9df; }
.header-stats { display: flex; gap: 20px; color: #e8dcf7; font-size: 12px; white-space: nowrap; }
.header-stats strong { margin-right: 5px; color: #f8e8ff; font-size: 20px; }
.mode-tabs { display: flex; flex: 0 0 auto; gap: 5px; width: fit-content; padding: 4px; border: 1px solid rgba(205, 158, 239, .2); border-radius: 12px; background: rgba(22, 17, 63, .44); backdrop-filter: blur(10px); }
.mode-tab { display: inline-flex; align-items: center; gap: 8px; min-height: 38px; padding: 0 16px; border: 1px solid transparent; border-radius: 8px; background: transparent; color: #c9bddb; cursor: pointer; font-size: 13px; white-space: nowrap; }
.mode-tab:hover { color: #fff; background: rgba(255, 255, 255, .08); }
.mode-tab.is-active { border-color: rgba(113, 236, 236, .42); background: rgba(77, 214, 220, .17); color: #b9ffff; box-shadow: inset 0 0 20px rgba(89, 206, 220, .08); }
.detection-layout { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(325px, .82fr); gap: 18px; flex: 1 1 auto; max-height: 100%; min-height: 0; overflow: hidden; }
.detection-main-column, .detection-side-column { display: flex; flex-direction: column; gap: 18px; min-width: 0; min-height: 0; overflow: hidden; }
.detection-main-column { overflow-y: auto; padding-right: 3px; }
.detection-side-column { overflow: hidden; padding-right: 3px; }
.surface-card { border: 1px solid rgba(215, 160, 243, .24); border-radius: 14px; background: rgba(25, 20, 68, .52); box-shadow: 0 12px 35px rgba(8, 3, 27, .17); backdrop-filter: blur(12px); }
.preview-card { display: flex; flex: 1 1 auto; flex-direction: column; min-height: 0; padding: 21px; }
.preview-card .drop-zone, .preview-card .realtime-placeholder, .preview-card .file-preview-area { flex: 1 1 auto; min-height: 310px; }
.result-card { flex: 0 0 auto; padding: 21px; }
.settings-card { flex: 0 1 56%; min-height: 0; overflow-y: auto; padding: 20px; scrollbar-color: rgba(142, 228, 232, .72) transparent; scrollbar-width: thin; }
.settings-card > .card-heading--compact { margin-top: 9px; }
.task-card { flex: 1 1 44%; min-height: 0; padding: 20px; }
.card-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; margin-bottom: 17px; }
.card-heading--compact { margin-bottom: 15px; }
.card-heading h2 { margin: 0; color: #fff5ff; font-size: 17px; font-weight: 650; }
.card-heading p { margin: 5px 0 0; color: #bbaecf; font-size: 12px; }
.step-label { display: none; }
.task-heading-icon { color: #9a8bba; }
.drop-zone { position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 310px; overflow: hidden; border: 1px dashed rgba(153, 224, 235, .44); border-radius: 11px; background: rgba(18, 21, 69, .38); color: #e8dcf7; transition: border-color 160ms ease, background 160ms ease; }
.drop-zone.is-dragging { border-color: #75f1ec; background: rgba(75, 196, 217, .13); }
.file-input { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer; }
.file-input--hidden { inset: auto; width: 1px; height: 1px; overflow: hidden; }
.drop-icon, .realtime-icon { display: grid; place-items: center; width: 58px; height: 58px; margin-bottom: 14px; border: 1px solid rgba(111, 228, 232, .46); border-radius: 16px; background: rgba(73, 199, 213, .13); color: #9ef5f0; box-shadow: 0 0 26px rgba(68, 206, 218, .14); }
.drop-zone strong, .realtime-placeholder strong { font-size: 15px; font-weight: 600; }
.drop-zone span, .realtime-placeholder span { margin-top: 9px; color: #a99abd; font-size: 12px; }
.realtime-placeholder { display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 310px; border: 1px solid rgba(198, 163, 232, .18); border-radius: 11px; background: rgba(18, 21, 69, .38); text-align: center; }
.realtime-placeholder .secondary-button { position: relative; margin-top: 20px; }
.secondary-button, .change-file-button, .manage-scene-button { display: inline-flex; align-items: center; justify-content: center; gap: 7px; border: 1px solid rgba(185, 157, 224, .3); border-radius: 8px; background: rgba(255, 255, 255, .06); color: #d7c9e8; cursor: pointer; font-size: 12px; }
.secondary-button { min-height: 34px; padding: 0 14px; }
.secondary-button:hover, .change-file-button:hover, .manage-scene-button:hover { border-color: rgba(118, 235, 235, .52); color: #a8ffff; }
.file-preview-area { position: relative; min-height: 310px; padding-bottom: 37px; }
.image-preview-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; max-height: 310px; overflow-y: auto; padding: 2px; }
.image-preview-item { position: relative; min-width: 0; overflow: hidden; border: 1px solid rgba(188, 155, 225, .28); border-radius: 9px; background: rgba(8, 11, 43, .55); aspect-ratio: 1.35; }
.image-preview-item img { width: 100%; height: 100%; display: block; object-fit: contain; }
.file-caption { position: absolute; right: 0; bottom: 0; left: 0; display: flex; justify-content: space-between; gap: 8px; padding: 18px 8px 7px; background: linear-gradient(transparent, rgba(7, 6, 25, .88)); color: #f5eaff; font-size: 10px; }
.file-caption span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file-caption small { flex: 0 0 auto; color: #bbb0cd; }
.remove-file, .icon-button { display: grid; place-items: center; border: 0; cursor: pointer; }
.remove-file { position: absolute; top: 7px; right: 7px; width: 25px; height: 25px; border-radius: 50%; background: rgba(14, 9, 39, .7); color: #f0cce6; }
.remove-file:hover { background: #c951a4; color: #fff; }
.change-file-button { position: absolute; right: 0; bottom: 0; min-height: 31px; padding: 0 11px; }
.video-preview { position: relative; height: 310px; overflow: hidden; border: 1px solid rgba(188, 155, 225, .28); border-radius: 9px; background: #0c102f; }
.video-preview video { width: 100%; height: 100%; object-fit: contain; }
.video-overlay { position: absolute; right: 10px; bottom: 10px; left: 10px; display: flex; align-items: center; gap: 7px; padding: 8px 10px; border-radius: 7px; background: rgba(9, 8, 35, .78); color: #e8dff3; font-size: 12px; }
.video-overlay span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.defect-boxes { position: absolute; inset: 0; pointer-events: none; }
.defect-box { position: absolute; display: block; border: 2px solid #ff73c8; box-shadow: 0 0 10px rgba(255, 90, 190, .56); }
.defect-box small { position: absolute; top: -19px; left: -2px; padding: 3px 5px; background: #d849a4; color: #fff; font-size: 9px; white-space: nowrap; }
.result-status { display: inline-flex; align-items: center; gap: 5px; color: #91eee6; font-size: 12px; }
.result-summary { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 17px; }
.result-summary div { display: grid; gap: 5px; padding: 12px; border: 1px solid rgba(151, 221, 229, .16); border-radius: 8px; background: rgba(47, 192, 204, .07); }
.result-summary strong { overflow: hidden; color: #f8eaff; font-size: 20px; text-overflow: ellipsis; white-space: nowrap; }
.result-summary span { color: #bbaecc; font-size: 11px; }
.result-table-wrap { overflow-x: auto; }
.result-table { width: 100%; min-width: 580px; border-collapse: collapse; color: #d7ccdf; font-size: 12px; }
.result-table th { padding: 0 10px 10px; color: #9e91b7; font-size: 11px; font-weight: 500; text-align: left; }
.result-table td { padding: 11px 10px; border-top: 1px solid rgba(200, 157, 228, .13); }
.defect-type { display: inline-flex; align-items: center; gap: 7px; color: #f7e9ff; }
.defect-marker { width: 7px; height: 7px; border-radius: 50%; background: #fa6dbf; box-shadow: 0 0 8px #fa6dbf; }
.field-label { display: grid; gap: 7px; margin-top: 13px; color: #c8bad8; font-size: 11px; }
.field-label:first-of-type { margin-top: 0; }
.select-wrap { display: flex; align-items: center; gap: 7px; min-height: 38px; padding: 0 10px; border: 1px solid rgba(183, 153, 218, .25); border-radius: 8px; background: rgba(8, 10, 40, .34); color: #92e7e7; }
.select-wrap select, .field-label input[type='text'] { width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; color: #f1e8f9; font-size: 12px; }
.select-wrap select option { background: #201a4b; color: #fff; }
.field-label input[type='text'] { min-height: 38px; padding: 0 10px; border: 1px solid rgba(183, 153, 218, .25); border-radius: 8px; background: rgba(8, 10, 40, .34); }
.field-label input[type='text']::placeholder { color: #837a99; }
.manage-scene-button { width: 100%; min-height: 31px; margin-top: 8px; }
.field-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); align-items: start; gap: 12px; margin-top: 5px; }
.field-grid .field-label { min-width: 0; margin-top: 0; white-space: nowrap; }
.field-grid .field-label > span { display: block; height: 16px; line-height: 16px; }
.range-line { display: grid; grid-template-columns: minmax(0, 1fr) 34px; align-items: center; gap: 7px; }
.range-line input { width: 100%; min-width: 0; accent-color: #70e3e1; }
.range-line output { width: 34px; color: #91eee6; font-family: monospace; font-size: 11px; text-align: right; }
.run-button { display: inline-flex; align-items: center; justify-content: center; gap: 8px; width: 100%; min-height: 42px; margin-top: 20px; border: 1px solid rgba(102, 232, 231, .58); border-radius: 9px; background: linear-gradient(110deg, rgba(59, 197, 207, .28), rgba(218, 75, 169, .3)); color: #ecffff; cursor: pointer; font-size: 13px; font-weight: 650; box-shadow: 0 0 22px rgba(92, 205, 214, .12); }
.run-button:hover:not(:disabled) { border-color: #abffff; box-shadow: 0 0 26px rgba(91, 223, 225, .24); }
.run-button:disabled { cursor: not-allowed; opacity: .42; }
.spinner { width: 15px; height: 15px; border: 2px solid rgba(255,255,255,.3); border-top-color: #fff; border-radius: 50%; animation: spin .8s linear infinite; }
.action-hint { display: flex; align-items: center; justify-content: center; gap: 5px; margin: 10px 0 0; color: #887b9d; font-size: 11px; text-align: center; }
.action-hint--success { color: #8ee7d8; }
@keyframes spin { to { transform: rotate(360deg); } }
.task-card { display: flex; flex-direction: column; flex: 1 1 270px; min-height: 250px; overflow: hidden; }
.task-list { display: flex; flex-direction: column; gap: 6px; min-height: 0; overflow-y: auto; padding-right: 3px; scrollbar-color: rgba(240, 119, 198, .72) transparent; scrollbar-width: thin; }
.settings-card::-webkit-scrollbar, .task-list::-webkit-scrollbar { width: 9px; height: 9px; }
.settings-card::-webkit-scrollbar-track, .task-list::-webkit-scrollbar-track { background: transparent; border-radius: 999px; }
.settings-card::-webkit-scrollbar-thumb { border: 2px solid transparent; border-radius: 999px; background: rgba(142, 228, 232, .72); background-clip: padding-box; }
.task-list::-webkit-scrollbar-thumb { border: 2px solid transparent; border-radius: 999px; background: rgba(240, 119, 198, .72); background-clip: padding-box; }
.settings-card::-webkit-scrollbar-thumb:hover { background: #9af5f0; background-clip: padding-box; }
.task-list::-webkit-scrollbar-thumb:hover { background: #ff8bce; background-clip: padding-box; }
.task-item { display: grid; grid-template-columns: 29px minmax(0, 1fr) auto; align-items: center; gap: 9px; width: 100%; min-height: 64px; padding: 8px; border: 1px solid transparent; border-radius: 8px; background: rgba(9, 12, 45, .23); color: #f0e7f8; cursor: pointer; text-align: left; }
.task-item:hover { border-color: rgba(115, 224, 229, .3); background: rgba(71, 187, 207, .1); }
.task-item.is-selected { border-color: rgba(113, 233, 231, .45); background: rgba(70, 200, 211, .14); }
.task-icon { display: grid; place-items: center; width: 29px; height: 29px; border-radius: 7px; background: rgba(209, 80, 176, .15); color: #f18bd0; }
.task-info, .task-meta { display: grid; min-width: 0; gap: 4px; }
.task-info strong { overflow: hidden; color: #f4eaff; font-size: 12px; font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.task-info small, .task-meta small { overflow: hidden; color: #9f91b3; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }
.task-meta { justify-items: end; }
.task-status { font-size: 10px; }
.status-completed { color: #91eee6; }
.status-cancelled { color: #bdacc9; }
.dialog-backdrop { position: fixed; z-index: 50; inset: 0; display: grid; place-items: center; padding: 20px; background: rgba(5, 4, 25, .54); backdrop-filter: blur(6px); }
.scene-dialog { width: min(560px, 100%); max-height: min(720px, 90vh); overflow-y: auto; padding: 22px; border: 1px solid rgba(215, 160, 243, .38); border-radius: 14px; background: #211b4f; box-shadow: 0 20px 70px rgba(4, 2, 21, .42); }
.dialog-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; }
.dialog-header h2, .new-scene-form h3 { margin: 0; color: #fff5ff; font-size: 18px; }
.dialog-header p { margin: 6px 0 0; color: #b7a9ca; font-size: 12px; }
.icon-button { width: 31px; height: 31px; border-radius: 7px; background: rgba(255,255,255,.08); color: #cdbddd; }
.icon-button:hover { color: #fff; background: rgba(218, 75, 169, .3); }
.scene-list { display: grid; gap: 7px; margin: 20px 0; }
.scene-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px; border: 1px solid rgba(183, 153, 218, .19); border-radius: 8px; background: rgba(9, 12, 45, .28); }
.scene-row.is-current { border-color: rgba(110, 231, 229, .43); background: rgba(65, 191, 204, .1); }
.scene-row span { display: grid; min-width: 0; gap: 4px; }
.scene-row strong { color: #f3eafa; font-size: 12px; }
.scene-row small { color: #a99abb; font-size: 11px; }
.scene-select { flex: 0 0 auto; min-height: 28px; padding: 0 9px; border: 1px solid rgba(115, 227, 227, .35); border-radius: 6px; background: transparent; color: #9cece9; cursor: pointer; font-size: 11px; }
.new-scene-form { padding-top: 17px; border-top: 1px solid rgba(213, 168, 236, .16); }
.new-scene-form h3 { margin-bottom: 4px; font-size: 14px; }
@media (max-width: 1080px) { .detection-layout { grid-template-columns: minmax(0, 1.35fr) minmax(290px, .9fr); } .mode-tab { padding-inline: 12px; } .detection-page { padding-inline: clamp(22px, 4vw, 70px); } }
@media (max-width: 800px) { .detection-page { overflow-y: auto; } .detection-header { align-items: flex-start; flex-direction: column; gap: 14px; } .header-stats { gap: 14px; } .mode-tabs { width: 100%; overflow-x: auto; } .mode-tab { flex: 0 0 auto; } .detection-layout { display: flex; flex-direction: column; overflow: visible; } .detection-main-column, .detection-side-column { overflow: visible; } .preview-card { flex: 0 0 auto; min-height: 350px; } .preview-card .drop-zone, .preview-card .realtime-placeholder, .preview-card .file-preview-area { flex: 0 0 auto; } .settings-card, .task-card { flex: 0 0 auto; min-height: 0; } .task-card { min-height: 300px; } }
@media (max-width: 480px) { .detection-page { gap: 14px; padding: 18px 14px 22px; } .detection-header h1 { font-size: 32px; } .detection-header p { line-height: 1.6; } .header-stats { width: 100%; justify-content: space-between; } .preview-card, .result-card, .settings-card, .task-card { padding: 15px; } .field-grid, .result-summary { grid-template-columns: 1fr; } .drop-zone, .realtime-placeholder, .file-preview-area { min-height: 265px; } .video-preview { height: 265px; } .image-preview-grid { max-height: 265px; } .task-item { grid-template-columns: 29px minmax(0, 1fr); } .task-meta { display: none; } }
.settings-card > .field-label:nth-of-type(3) { display: none; }
.backend-error { margin: 10px 0 0; color: #ff9fcf; font-size: 12px; line-height: 1.5; }
</style>
