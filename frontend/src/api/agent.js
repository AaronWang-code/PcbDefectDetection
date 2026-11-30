import request from './request'

export function chat(payload) {
  return request.post('/agent/chat', payload)
}

export function conversations(params = {}) {
  return request.get('/agent/conversations', { params })
}

export function conversationMessages(conversationId) {
  return request.get(`/agent/conversations/${conversationId}/messages`)
}

export function deleteConversation(conversationId) {
  return request.delete(`/agent/conversations/${conversationId}`)
}
