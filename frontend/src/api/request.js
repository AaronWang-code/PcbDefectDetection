import axios from 'axios'

const request = axios.create({
  baseURL: '/api/v1',
  withCredentials: true,
  timeout: 30000,
})

request.interceptors.response.use(
  response => {
    const envelope = response.data
    if (envelope && typeof envelope === 'object' && 'code' in envelope && 'data' in envelope) {
      if (envelope.code >= 400) {
        const error = new Error(envelope.message || '请求失败')
        error.response = response
        throw error
      }
      return envelope.data
    }
    return envelope
  },
  error => {
    const message = error.response?.data?.message || error.message || '请求失败'
    error.message = message
    if (error.response?.status === 401 && !['/login', '/register'].includes(window.location.pathname) && !['/auth/login', '/auth/register'].includes(error.config?.url)) {
      const returnTo = window.location.pathname + window.location.search + window.location.hash
      window.location.assign(`/login?redirect=${encodeURIComponent(returnTo)}`)
    }
    return Promise.reject(error)
  },
)

export default request
