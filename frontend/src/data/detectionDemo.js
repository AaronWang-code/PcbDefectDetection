export const DETECTION_STORAGE_KEY = 'pcbguard-detection-workbench'

export const DEFAULT_SCENES = [
  { id: 'surface-mount', name: '表面贴装检测', description: '识别焊点、元件和线路板表面缺陷' },
  { id: 'solder-joint', name: '焊点质量检测', description: '重点分析虚焊、连焊和少锡问题' },
  { id: 'component-check', name: '元件装配检测', description: '检查元件缺失、偏移和方向异常' },
]

export const DEFAULT_TASKS = [
  { id: 'task-240718-01', name: '主板 A 面抽检', mode: 'single', scene: '表面贴装检测', status: 'completed', statusLabel: '已完成', count: 1, defects: 3, createdAt: '今天 14:32', model: 'PCB-YOLO v2.4' },
  { id: 'task-240718-02', name: '产线批量复核', mode: 'batch', scene: '焊点质量检测', status: 'completed', statusLabel: '已完成', count: 24, defects: 18, createdAt: '今天 11:08', model: 'PCB-YOLO v2.4' },
  { id: 'task-240717-03', name: '夜班样本检测', mode: 'single', scene: '元件装配检测', status: 'completed', statusLabel: '已完成', count: 1, defects: 1, createdAt: '昨天 22:16', model: 'PCB-YOLO v2.3' },
  { id: 'task-240717-04', name: '相机标定样本', mode: 'video', scene: '表面贴装检测', status: 'cancelled', statusLabel: '已取消', count: 1, defects: 0, createdAt: '昨天 16:40', model: 'PCB-YOLO v2.4' },
]

export function readDetectionState() {
  try {
    const saved = JSON.parse(localStorage.getItem(DETECTION_STORAGE_KEY) || '{}')
    return {
      scenes: Array.isArray(saved.scenes) && saved.scenes.length ? saved.scenes : DEFAULT_SCENES,
      tasks: Array.isArray(saved.tasks) && saved.tasks.length ? saved.tasks : DEFAULT_TASKS,
    }
  } catch {
    return { scenes: DEFAULT_SCENES, tasks: DEFAULT_TASKS }
  }
}

export function saveDetectionState(state) {
  localStorage.setItem(DETECTION_STORAGE_KEY, JSON.stringify({
    scenes: state.scenes || DEFAULT_SCENES,
    tasks: state.tasks || DEFAULT_TASKS,
  }))
}
