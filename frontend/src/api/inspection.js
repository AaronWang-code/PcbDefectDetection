import request from './request'

export function scenes() {
  return request.get('/scenes')
}

export function models(params = {}) {
  return request.get('/models', { params })
}

export function versions(modelId) {
  return request.get(`/models/${modelId}/versions`)
}

export function createTask(data) {
  return request.post('/inspection-tasks', data)
}

export function tasks(params = {}) {
  return request.get('/inspection-tasks', { params })
}

export function task(id) {
  return request.get(`/inspection-tasks/${id}`)
}

export function results(id) {
  return request.get(`/inspection-tasks/${id}/results`)
}

export function defects(id) {
  return request.get(`/inspection-tasks/${id}/defects`)
}
