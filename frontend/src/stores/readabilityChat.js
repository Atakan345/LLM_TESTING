import { defineStore } from 'pinia'
import axios from 'axios'

export const useReadabilityChatStore = defineStore('readabilityChat', {
  state: () => ({
    sessionId: null,
    messages: [],
    isSending: false,
    loading: false,
    error: null,
    ended: false,
  }),
  actions: {
    async startSession(model) {
      this.error = null
      const resp = await axios.post('http://localhost:5000/readability/sessions', { model })
      this.sessionId = resp.data.sessionId
      this.messages = []
      this.ended = false
      return this.sessionId
    },
    async loadMessages() {
      if (!this.sessionId) return
      this.loading = true
      this.error = null
      try {
        const resp = await axios.get(`http://localhost:5000/readability/sessions/${this.sessionId}/messages`)
        this.messages = resp.data.messages || []
      } catch (e) {
        this.error = e?.message || 'Failed to load messages'
      } finally {
        this.loading = false
      }
    },
    async sendMessage({ content, model, apiKey, temperature, maxTokens }) {
      if (!this.sessionId) throw new Error('No active session')
      if (this.ended) throw new Error('Session already ended')
      this.isSending = true
      this.error = null
      try {
        const resp = await axios.post(`http://localhost:5000/readability/sessions/${this.sessionId}/message`, {
          role: 'user',
          content,
          api_key: apiKey,
          model,
          temperature,
          max_tokens: maxTokens,
        })
        const { user, assistant } = resp.data
        this.messages.push(user)
        this.messages.push(assistant)
        return assistant
      } catch (e) {
        const msg = e?.response?.data?.error || e?.message || 'Failed to send message'
        this.error = msg
        throw e
      } finally {
        this.isSending = false
      }
    },
    async endSession() {
      if (!this.sessionId) return
      try {
        await axios.post(`http://localhost:5000/readability/sessions/${this.sessionId}/end`)
        this.ended = true
      } catch (e) {
        this.error = e?.message || 'Failed to end session'
        throw e
      }
    }
  }
})
