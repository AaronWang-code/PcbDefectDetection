<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  Aim,
  ArrowRight,
  Box,
  Clock,
  Cpu,
  DataAnalysis,
  Files,
  Refresh,
  Warning,
} from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getDashboardOverview } from '../api/dashboard'

const PERIODS = [
  { value: 7, label: '近 7 天' },
  { value: 30, label: '近 30 天' },
]

const period = ref(7)
const dashboard = ref(createEmptyDashboard(7))
const loading = ref(true)
const errorMessage = ref('')

const trendChartRef = ref(null)
const defectChartRef = ref(null)
const sceneChartRef = ref(null)
let trendChart
let defectChart
let sceneChart
let requestSequence = 0

const stats = computed(() => [
  { label: '检测任务', value: dashboard.value.stats.tasks, icon: Aim, tone: 'teal', hint: '累计检测任务' },
  { label: '数据集', value: dashboard.value.stats.datasets, icon: Files, tone: 'blue', hint: '已登记数据集' },
  { label: '模型数量', value: dashboard.value.stats.models, icon: Cpu, tone: 'amber', hint: '可用模型版本' },
  { label: '发现缺陷', value: dashboard.value.stats.defects, icon: Warning, tone: 'coral', hint: '累计缺陷目标' },
])

const periodLabel = computed(() => PERIODS.find(item => item.value === period.value)?.label || '')

function numberOrZero(value) {
  const number = Number(value)
  return Number.isFinite(number) ? number : 0
}

function toDateKey(date) {
  return date.toISOString().slice(0, 10)
}

function formatDateLabel(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return `${date.getMonth() + 1}/${date.getDate()}`
}

function createEmptySeries(days) {
  const today = new Date()
  return Array.from({ length: days }, (_, index) => {
    const date = new Date(today)
    date.setDate(today.getDate() - days + index + 1)
    return { date: toDateKey(date), tasks: 0, defects: 0 }
  })
}

function createEmptyDashboard(days) {
  return {
    stats: { tasks: 0, datasets: 0, models: 0, defects: 0 },
    trend: createEmptySeries(days),
    defects: [],
    scenes: [],
    activities: [],
  }
}

function unwrapResponse(response) {
  return response?.data?.data ?? response?.data ?? response ?? null
}

function pickArray(data, keys) {
  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key]
  }
  return []
}

function normalizeDistribution(items, nameKeys = ['name', 'label', 'class_name'], valueKeys = ['value', 'count', 'total']) {
  return items
    .map(item => ({
      name: nameKeys.map(key => item?.[key]).find(Boolean) || '未命名',
      value: numberOrZero(valueKeys.map(key => item?.[key]).find(value => value !== undefined)),
    }))
    .filter(item => item.value > 0)
}

function normalizeActivities(data) {
  const items = pickArray(data, ['recent_activities', 'recent_detections', 'activities'])
  return items.map(item => ({
    type: item.type || item.task_type || '检测',
    description: item.description || item.message || `完成检测任务，发现 ${numberOrZero(item.total_defects ?? item.total_objects)} 个目标`,
    time: item.time || item.created_at || item.completed_at || '',
  }))
}

function normalizeTrend(data, days) {
  const series = Array.isArray(data?.series) ? data.series : []
  return series.slice(-days).map(item => ({
    date: item.date || item.day || item.label || '',
    tasks: numberOrZero(item.task_count ?? item.tasks ?? item.count),
    defects: numberOrZero(item.defect_count ?? item.defects),
  }))
}

function normalizeDashboard(data, days) {
  const fallback = createEmptyDashboard(days)
  const trend = normalizeTrend(data, days)
  const defects = normalizeDistribution(
    pickArray(data, ['defect_distribution', 'class_distribution', 'defects']),
    ['name', 'label', 'class_name'],
  )
  const scenes = normalizeDistribution(
    pickArray(data, ['scene_distribution', 'scene_stats', 'scenes']),
    ['name', 'label', 'scene_name'],
  )
  const activities = normalizeActivities(data)
  const suppliedChartData = trend.length > 0 || defects.length > 0 || scenes.length > 0 || activities.length > 0

  return {
    stats: {
      tasks: numberOrZero(data.task_count),
      datasets: numberOrZero(data.dataset_count),
      models: numberOrZero(data.model_count),
      defects: numberOrZero(data.defect_count),
    },
    trend,
    defects,
    scenes,
    activities,
    hasChartData: suppliedChartData,
    fallback,
  }
}

function getDateParams(days) {
  const today = new Date()
  const from = new Date(today)
  from.setDate(today.getDate() - days + 1)
  return { from: toDateKey(from), to: toDateKey(today) }
}

async function loadDashboard() {
  const sequence = ++requestSequence
  loading.value = true
  errorMessage.value = ''

  try {
    const response = await getDashboardOverview(getDateParams(period.value))
    const data = unwrapResponse(response)

    if (!data || typeof data !== 'object' || Object.keys(data).length === 0) {
      dashboard.value = createEmptyDashboard(period.value)
    } else {
      const normalized = normalizeDashboard(data, period.value)
      const fallback = normalized.fallback
      dashboard.value = {
        stats: normalized.stats,
        trend: normalized.trend.length ? normalized.trend : fallback.trend,
        defects: normalized.defects.length ? normalized.defects : [],
        scenes: normalized.scenes.length ? normalized.scenes : [],
        activities: normalized.activities.length ? normalized.activities : [],
      }
    }
  } catch (error) {
    dashboard.value = createEmptyDashboard(period.value)
    errorMessage.value = error?.response?.data?.message || error?.message || '统计接口暂时不可用。'
  } finally {
    if (sequence === requestSequence) {
      loading.value = false
      await nextTick()
      renderCharts()
    }
  }
}

function disposeCharts() {
  trendChart?.dispose()
  defectChart?.dispose()
  sceneChart?.dispose()
  trendChart = null
  defectChart = null
  sceneChart = null
}

function renderCharts() {
  disposeCharts()

  if (trendChartRef.value && dashboard.value.trend.length) {
    trendChart = echarts.init(trendChartRef.value)
    trendChart.setOption({
      animationDuration: 500,
      grid: { top: 24, right: 18, bottom: 28, left: 44 },
      tooltip: { trigger: 'axis', confine: true },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: dashboard.value.trend.map(item => formatDateLabel(item.date)),
        axisLine: { lineStyle: { color: '#d8d7cf' } },
        axisLabel: { color: '#87867f' },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: '#eeece5' } },
        axisLabel: { color: '#87867f' },
      },
      series: [{
        name: '检测任务',
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: dashboard.value.trend.map(item => item.tasks),
        lineStyle: { width: 3, color: '#0d6b65' },
        itemStyle: { color: '#0d6b65' },
        areaStyle: { color: 'rgba(13, 107, 101, 0.12)' },
      }],
    })
  }

  if (defectChartRef.value && dashboard.value.defects.length) {
    defectChart = echarts.init(defectChartRef.value)
    defectChart.setOption({
      tooltip: { trigger: 'item', confine: true },
      legend: { bottom: 0, left: 'center', itemWidth: 8, itemHeight: 8, textStyle: { color: '#696861' } },
      series: [{
        type: 'pie',
        radius: ['48%', '72%'],
        center: ['50%', '44%'],
        avoidLabelOverlap: true,
        itemStyle: { borderColor: '#faf9f5', borderWidth: 3 },
        label: { show: false },
        data: dashboard.value.defects,
        color: ['#0d6b65', '#3c9d92', '#e6a23c', '#d86b5d', '#8d8c84'],
      }],
    })
  }

  if (sceneChartRef.value && dashboard.value.scenes.length) {
    sceneChart = echarts.init(sceneChartRef.value)
    sceneChart.setOption({
      grid: { top: 16, right: 18, bottom: 44, left: 42 },
      tooltip: { trigger: 'axis', confine: true },
      xAxis: {
        type: 'category',
        data: dashboard.value.scenes.map(item => item.name),
        axisLabel: { color: '#87867f', interval: 0, rotate: 18 },
        axisLine: { lineStyle: { color: '#d8d7cf' } },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: '#eeece5' } },
        axisLabel: { color: '#87867f' },
      },
      series: [{
        type: 'bar',
        barMaxWidth: 34,
        data: dashboard.value.scenes.map(item => item.value),
        itemStyle: { color: '#3c9d92', borderRadius: [4, 4, 0, 0] },
      }],
    })
  }
}

function resizeCharts() {
  trendChart?.resize()
  defectChart?.resize()
  sceneChart?.resize()
}

function getActivityTone(type) {
  if (type.includes('模型')) return 'amber'
  if (type.includes('数据')) return 'blue'
  return 'teal'
}

function formatActivityTime(value) {
  if (!value) return '时间未知'
  if (/今天|昨天|前天/.test(value)) return value
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

watch(period, loadDashboard)

onMounted(loadDashboard)
onMounted(() => window.addEventListener('resize', resizeCharts))
onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  disposeCharts()
})
</script>

<template>
  <div class="dashboard-page">
    <div class="dashboard-toolbar">
      <div>
        <p class="dashboard-summary">快速查看检测平台的运行状态与缺陷趋势</p>
      </div>
      <div class="dashboard-actions">
        <el-button class="refresh-button" :icon="Refresh" :loading="loading" circle aria-label="刷新总览" title="刷新总览" @click="loadDashboard" />
      </div>
    </div>

    <div v-if="errorMessage" class="dashboard-alert" role="status">
      <el-icon aria-hidden="true"><Warning /></el-icon>
      <span>{{ errorMessage }}</span>
      <button type="button" @click="loadDashboard">重试</button>
    </div>

    <div class="stats-grid" aria-label="关键统计">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <div class="stat-card__topline">
          <span class="stat-card__label">{{ item.label }}</span>
          <span class="stat-card__icon" :class="`stat-card__icon--${item.tone}`">
            <el-icon :size="18" aria-hidden="true"><component :is="item.icon" /></el-icon>
          </span>
        </div>
        <strong class="stat-card__value">{{ item.value.toLocaleString() }}</strong>
        <span class="stat-card__hint">{{ item.hint }}</span>
      </article>
    </div>

    <div class="chart-grid chart-grid--top">
      <section class="chart-card chart-card--trend">
        <div class="card-heading">
          <div>
            <h2>检测任务趋势</h2>
          </div>
          <el-radio-group v-model="period" size="small" aria-label="趋势周期">
            <el-radio-button v-for="item in PERIODS" :key="item.value" :value="item.value">{{ item.label }}</el-radio-button>
          </el-radio-group>
        </div>
        <div v-if="loading" class="chart-empty">正在加载 {{ periodLabel }} 数据…</div>
        <div v-else-if="dashboard.trend.length" ref="trendChartRef" class="chart-container" aria-label="检测任务趋势图" />
        <div v-else class="chart-empty">暂无趋势数据</div>
      </section>

      <section class="chart-card">
        <div class="card-heading">
          <div>
            <h2>缺陷类型分布</h2>
          </div>
          <el-icon class="heading-icon" :size="20" aria-hidden="true"><DataAnalysis /></el-icon>
        </div>
        <div v-if="dashboard.defects.length" ref="defectChartRef" class="chart-container chart-container--donut" aria-label="缺陷类型分布图" />
        <div v-else class="chart-empty">暂无缺陷类型数据</div>
      </section>
    </div>

    <div class="chart-grid chart-grid--bottom">
      <section class="chart-card">
        <div class="card-heading">
          <div>
            <h2>检测场景分布</h2>
          </div>
          <el-icon class="heading-icon" :size="20" aria-hidden="true"><Box /></el-icon>
        </div>
        <div v-if="dashboard.scenes.length" ref="sceneChartRef" class="chart-container" aria-label="检测场景分布图" />
        <div v-else class="chart-empty">暂无检测场景数据</div>
      </section>

      <section class="activity-card">
        <div class="card-heading">
          <div>
            <h2>最近活动</h2>
          </div>
          <router-link class="text-action" to="/history">查看全部 <el-icon :size="14" aria-hidden="true"><ArrowRight /></el-icon></router-link>
        </div>
        <div v-if="dashboard.activities.length" class="activity-list">
          <div v-for="activity in dashboard.activities" :key="`${activity.time}-${activity.description}`" class="activity-item">
            <span class="activity-marker" :class="`activity-marker--${getActivityTone(activity.type)}`" aria-hidden="true" />
            <div class="activity-item__body">
              <div class="activity-item__meta">
                <span class="activity-type" :class="`activity-type--${getActivityTone(activity.type)}`">{{ activity.type }}</span>
                <time>{{ formatActivityTime(activity.time) }}</time>
              </div>
              <p>{{ activity.description }}</p>
            </div>
          </div>
        </div>
        <div v-else class="chart-empty">暂无最近活动</div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.dashboard-page {
  display: grid;
  gap: 22px;
}

.dashboard-toolbar,
.dashboard-actions,
.card-heading,
.stat-card__topline,
.activity-item__meta {
  display: flex;
  align-items: center;
}

.dashboard-toolbar,
.card-heading {
  justify-content: space-between;
  gap: 18px;
}

.dashboard-summary {
  margin: 0;
  color: #696861;
  font-size: 14px;
}

.dashboard-actions {
  gap: 10px;
}

.refresh-button {
  border-color: #d9e9e5;
  background: #faf9f5;
  color: #0d6b65;
}

.dashboard-alert {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 11px 14px;
  border: 1px solid #f1d7ae;
  border-radius: 10px;
  background: #fff9ed;
  color: #7c5a21;
  font-size: 13px;
}

.dashboard-alert button {
  margin-left: auto;
  border: 0;
  background: transparent;
  color: #0d6b65;
  cursor: pointer;
  font-weight: 700;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.stat-card,
.chart-card,
.activity-card {
  border: 1px solid rgba(240, 238, 230, 0.95);
  border-radius: 14px;
  background: rgba(250, 249, 245, 0.72);
  backdrop-filter: blur(4px);
  box-shadow: 0 8px 26px rgba(48, 55, 45, 0.045);
}

.stat-card {
  display: grid;
  gap: 17px;
  min-height: 138px;
  padding: 18px 20px;
}

.stat-card__topline {
  justify-content: space-between;
  gap: 10px;
}

.stat-card__label,
.stat-card__hint {
  color: #696861;
  font-size: 13px;
}

.stat-card__icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
}

.stat-card__icon--teal { background: #e2f5f1; color: #0d6b65; }
.stat-card__icon--blue { background: #e8f0fb; color: #4e78a8; }
.stat-card__icon--amber { background: #fff2d9; color: #a8731b; }
.stat-card__icon--coral { background: #fde8e3; color: #bd6254; }

.stat-card__value {
  color: #141413;
  font-size: clamp(25px, 2.2vw, 32px);
  font-weight: 700;
  line-height: 1;
}

.stat-card__hint {
  color: #9a9992;
  font-size: 11px;
}

.chart-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(320px, 0.8fr);
  gap: 14px;
}

.chart-card,
.activity-card {
  min-width: 0;
  padding: 20px;
}

.card-heading {
  min-height: 36px;
  margin-bottom: 12px;
}

.card-heading h2 {
  margin: 0;
  color: #242421;
  font-size: 17px;
  font-weight: 650;
}

.heading-icon {
  color: #0d6b65;
}

.chart-container {
  width: 100%;
  height: 268px;
}

.chart-container--donut {
  height: 268px;
}

.chart-empty {
  display: grid;
  place-items: center;
  min-height: 268px;
  color: #9a9992;
  font-size: 13px;
}

.text-action {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #0d6b65;
  font-size: 12px;
  font-weight: 700;
  text-decoration: none;
}

.text-action:hover { color: #074f4b; }

.activity-list {
  display: grid;
  gap: 2px;
}

.activity-item {
  display: flex;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid #efede6;
}

.activity-item:last-child { border-bottom: 0; }

.activity-marker {
  flex: 0 0 auto;
  width: 8px;
  height: 8px;
  margin-top: 5px;
  border-radius: 50%;
}

.activity-marker--teal { background: #0d6b65; }
.activity-marker--blue { background: #4e78a8; }
.activity-marker--amber { background: #d0952b; }

.activity-item__body {
  min-width: 0;
  flex: 1;
}

.activity-item__meta {
  justify-content: space-between;
  gap: 10px;
}

.activity-type {
  font-size: 11px;
  font-weight: 700;
}

.activity-type--teal { color: #0d6b65; }
.activity-type--blue { color: #4e78a8; }
.activity-type--amber { color: #a8731b; }

.activity-item time {
  color: #a09f97;
  font-size: 11px;
  white-space: nowrap;
}

.activity-item p {
  overflow: hidden;
  margin: 7px 0 0;
  color: #4d4c48;
  font-size: 13px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 980px) {
  .stats-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .chart-grid { grid-template-columns: 1fr; }
}

@media (max-width: 540px) {
  .dashboard-toolbar { align-items: flex-start; }
  .dashboard-summary { max-width: 230px; line-height: 1.5; }
  .stats-grid { gap: 10px; }
  .stat-card { min-height: 124px; padding: 14px; }
  .stat-card__value { font-size: 24px; }
  .chart-card, .activity-card { padding: 16px; }
  .card-heading { align-items: flex-start; }
  .chart-container, .chart-container--donut, .chart-empty { height: 240px; min-height: 240px; }
  .activity-item p { white-space: normal; }
}
</style>
