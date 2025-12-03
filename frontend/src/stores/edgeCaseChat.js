import { defineStore } from 'pinia'
import axios from 'axios'

export const useEdgeCaseChatStore = defineStore('edgeCaseChat', {
    state: () => ({
        sessionId: null,
        messages: [],
        prompts: [],
        isSending: false,
        loading: false,
        error: null,
        ended: false,
        assistantTyping: false,
    }),
    actions: {
        async startSession(model) {
            this.error = null
            // Note the URL prefix: /toxicity/edge-case-chat
            const resp = await axios.post('http://localhost:5000/edge-case-chat/sessions', { model })
            this.sessionId = resp.data.sessionId
            this.messages = []
            this.ended = false
            this.assistantTyping = false
            return this.sessionId
        },
        async loadMessages() {
            if (!this.sessionId) return
            this.loading = true
            this.error = null
            try {
                const resp = await axios.get(`http://localhost:5000/edge-case-chat/sessions/${this.sessionId}/messages`)
                this.messages = resp.data.messages || []
            } catch (e) {
                this.error = e?.message || 'Failed to load messages'
            } finally {
                this.loading = false
            }
        },
        async loadPrompts() {
            try {
                const resp = await axios.get('http://localhost:5000/edge-case-chat/prompts?limit=0')
                this.prompts = resp.data.prompts || []
            } catch (e) {
                console.error('Failed to load prompts', e)
            }
        },
        async sendMessage({ content, model, apiKey, temperature, maxTokens }) {
            if (!this.sessionId) throw new Error('No active session')
            if (this.ended) throw new Error('Session already ended')
            this.isSending = true
            this.error = null
            const tempId = `temp-${Date.now()}`
            const tempUserMessage = {
                _id: tempId,
                sessionId: this.sessionId,
                role: 'user',
                content,
                createdAt: new Date().toISOString(),
                pending: true,
            }
            this.messages.push(tempUserMessage)
            this.assistantTyping = true
            try {
                const resp = await axios.post(`http://localhost:5000/edge-case-chat/sessions/${this.sessionId}/message`, {
                    role: 'user',
                    content,
                    api_key: apiKey,
                    model,
                    temperature,
                    max_tokens: maxTokens,
                })
                const { user, assistant } = resp.data
                const tempIndex = this.messages.findIndex(m => m._id === tempId)
                if (tempIndex !== -1) {
                    this.messages.splice(tempIndex, 1, user)
                } else {
                    this.messages.push(user)
                }
                this.messages.push(assistant)
                return assistant
            } catch (e) {
                const msg = e?.response?.data?.error || e?.message || 'Failed to send message'
                this.error = msg
                const tempIndex = this.messages.findIndex(m => m._id === tempId)
                if (tempIndex !== -1) {
                    this.messages.splice(tempIndex, 1)
                }
                throw e
            } finally {
                this.isSending = false
                this.assistantTyping = false
            }
        },
        async endSession() {
            if (!this.sessionId) return
            try {
                await axios.post(`http://localhost:5000/edge-case-chat/sessions/${this.sessionId}/end`)
                this.ended = true
            } catch (e) {
                this.error = e?.message || 'Failed to end session'
                throw e
            }
        }
    }
})
