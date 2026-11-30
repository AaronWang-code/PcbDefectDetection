export const MODEL_STORAGE_KEY = 'pcbguard-model-workbench'

export const DEFAULT_MODELS = [
  {
    id: 'model-pcb-yolo',
    name: 'PCB-YOLO',
    description: '面向线路板表面缺陷的目标检测模型，适合产线快速筛查。',
    architecture: 'YOLOv8',
    category: '缺陷检测',
    status: 'active',
    defaultVersion: 'v2.4',
    versions: [
      { id: 'pcb-yolo-v24', version: 'v2.4', fileName: 'pcb-yolo-v2.4.onnx', notes: '优化少锡与元件偏移识别', status: 'ready', isDefault: true, createdAt: '2026-07-14' },
      { id: 'pcb-yolo-v23', version: 'v2.3', fileName: 'pcb-yolo-v2.3.onnx', notes: '增加线路异常类别', status: 'ready', isDefault: false, createdAt: '2026-07-05' },
      { id: 'pcb-yolo-v22', version: 'v2.2', fileName: 'pcb-yolo-v2.2.onnx', notes: '初始生产版本', status: 'archived', isDefault: false, createdAt: '2026-06-18' },
    ],
    scenes: ['表面贴装检测', '元件装配检测'],
    updatedAt: '今天 15:06',
  },
  {
    id: 'model-solder-net',
    name: 'SolderNet',
    description: '针对焊点质量分析的专用模型，重点识别虚焊、连焊和少锡。',
    architecture: 'ResNet + FPN',
    category: '焊点分析',
    status: 'active',
    defaultVersion: 'v1.8',
    versions: [
      { id: 'solder-net-v18', version: 'v1.8', fileName: 'solder-net-v1.8.pt', notes: '提升低光照焊点召回率', status: 'ready', isDefault: true, createdAt: '2026-07-10' },
      { id: 'solder-net-v17', version: 'v1.7', fileName: 'solder-net-v1.7.pt', notes: '修复小焊盘误报', status: 'testing', isDefault: false, createdAt: '2026-07-02' },
    ],
    scenes: ['焊点质量检测'],
    updatedAt: '昨天 11:42',
  },
  {
    id: 'model-component',
    name: 'ComponentCheck',
    description: '识别元件缺失、偏移与方向异常，服务于装配复核流程。',
    architecture: 'RT-DETR',
    category: '装配检测',
    status: 'draft',
    defaultVersion: 'v0.9',
    versions: [
      { id: 'component-v09', version: 'v0.9', fileName: 'component-check-v0.9.pt', notes: '内部验证版本', status: 'testing', isDefault: true, createdAt: '2026-07-08' },
    ],
    scenes: ['元件装配检测'],
    updatedAt: '2026-07-08',
  },
  {
    id: 'model-surface-old',
    name: 'SurfaceInspect',
    description: '早期表面缺陷分类模型，保留用于历史任务追溯。',
    architecture: 'EfficientNet',
    category: '表面分类',
    status: 'archived',
    defaultVersion: 'v1.2',
    versions: [
      { id: 'surface-v12', version: 'v1.2', fileName: 'surface-inspect-v1.2.pt', notes: '历史生产版本', status: 'archived', isDefault: true, createdAt: '2026-05-21' },
    ],
    scenes: ['表面贴装检测'],
    updatedAt: '2026-06-01',
  },
]

export function readModelState() {
  try {
    const saved = JSON.parse(localStorage.getItem(MODEL_STORAGE_KEY) || '{}')
    return Array.isArray(saved.models) && saved.models.length ? saved.models : DEFAULT_MODELS
  } catch {
    return DEFAULT_MODELS
  }
}

export function saveModelState(models) {
  localStorage.setItem(MODEL_STORAGE_KEY, JSON.stringify({ models }))
}

export function createModelId() { return `model-${Date.now()}` }
export function createVersionId() { return `version-${Date.now()}` }
