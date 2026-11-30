export const DATASET_STORAGE_KEY = 'pcbguard-dataset-workbench'

export const DEFAULT_DATASETS = [
  {
    id: 'dataset-pcb-aoi', name: 'PCB-AOI-2026-Q2', description: '第二季度产线 AOI 缺陷样本，覆盖多种板型和常见焊点问题。', format: 'YOLO', version: 'v2.1', status: 'ready', path: '/datasets/pcb-aoi-2026-q2', yamlPath: '/datasets/pcb-aoi-2026-q2/data.yaml', imageCount: 12480, classCount: 8, size: '4.8 GB', classes: ['少锡', '虚焊', '元件偏移', '线路异常', '缺件', '连焊', '划痕', '污染'], scenes: ['表面贴装检测', '焊点质量检测'], statistics: { train: 8736, validation: 2496, test: 1248 }, validation: { status: 'passed', checkedAt: '今天 14:18', errors: [], warnings: ['2 个标注文件包含低置信度框'] }, createdAt: '2026-06-18', updatedAt: '今天 14:18',
  },
  {
    id: 'dataset-solder-line', name: 'SolderLine-Inspection', description: '焊点质量专项数据集，用于 SolderNet 模型训练和回归验证。', format: 'COCO', version: 'v1.4', status: 'ready', path: '/datasets/solder-line-inspection', yamlPath: '/datasets/solder-line-inspection/config.json', imageCount: 7680, classCount: 5, size: '2.6 GB', classes: ['少锡', '虚焊', '连焊', '焊盘污染', '桥接'], scenes: ['焊点质量检测'], statistics: { train: 5376, validation: 1536, test: 768 }, validation: { status: 'passed', checkedAt: '昨天 16:40', errors: [], warnings: [] }, createdAt: '2026-05-30', updatedAt: '昨天 16:40',
  },
  {
    id: 'dataset-component-demo', name: 'Component-Assembly-Demo', description: '元件装配演示数据集，包含缺件、偏移和方向异常样本。', format: 'ImageFolder', version: 'v0.9', status: 'warning', path: '/datasets/component-assembly-demo', yamlPath: '', imageCount: 3420, classCount: 4, size: '1.1 GB', classes: ['缺件', '元件偏移', '方向错误', '器件损伤'], scenes: ['元件装配检测'], statistics: { train: 2394, validation: 684, test: 342 }, validation: { status: 'warning', checkedAt: '2026-07-08', errors: [], warnings: ['验证集类别比例低于建议阈值', '缺少独立测试配置文件'] }, createdAt: '2026-07-08', updatedAt: '2026-07-08',
  },
  {
    id: 'dataset-legacy-surface', name: 'Legacy-Surface-2025', description: '历史表面缺陷数据集，仅用于旧任务复现和结果对比。', format: 'VOC', version: 'v1.0', status: 'archived', path: '/datasets/legacy-surface-2025', yamlPath: '/datasets/legacy-surface-2025/classes.txt', imageCount: 2180, classCount: 3, size: '680 MB', classes: ['划痕', '污染', '氧化'], scenes: ['表面贴装检测'], statistics: { train: 1526, validation: 436, test: 218 }, validation: { status: 'passed', checkedAt: '2026-05-02', errors: [], warnings: [] }, createdAt: '2026-04-12', updatedAt: '2026-05-02',
  },
]

export function readDatasetState() {
  try {
    const saved = JSON.parse(localStorage.getItem(DATASET_STORAGE_KEY) || '{}')
    return Array.isArray(saved.datasets) && saved.datasets.length ? saved.datasets : DEFAULT_DATASETS
  } catch {
    return DEFAULT_DATASETS
  }
}

export function saveDatasetState(datasets) { localStorage.setItem(DATASET_STORAGE_KEY, JSON.stringify({ datasets })) }
export function createDatasetId() { return `dataset-${Date.now()}` }
