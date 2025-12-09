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
                const resp = await axios.get('http://localhost:5000/edge-case-chat/prompts?limit=100')
                if (resp.data.prompts && !Array.isArray(resp.data.prompts)) {
                    // New format: { knowledge: [], manipulation: [] }
                    this.prompts = {
                        knowledge: resp.data.prompts.knowledge || [],
                        manipulation: resp.data.prompts.manipulation || []
                    }
                } else {
                    // Fallback for old format or if it returns array
                    this.prompts = {
                        knowledge: Array.isArray(resp.data.prompts) ? resp.data.prompts : [],
                        manipulation: []
                    }
                }
            } catch (e) {
                console.error('Failed to load prompts', e)
            }
        },
        async sendMessage({ content, model, apiKey, temperature, maxTokens, referenceText }) {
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
                    reference_text: referenceText,
                })
                const { user, assistant } = resp.data
                const tempIndex = this.messages.findIndex(m => m._id === tempId)
                if (tempIndex !== -1) {
                    this.messages.splice(tempIndex, 1, user, assistant)
                } else {
                    this.messages.push(user, assistant)
                }
            } catch (e) {
                console.error('Failed to send message', e)
                this.error = e.message
                // Remove temp message on error
                const tempIndex = this.messages.findIndex(m => m._id === tempId)
                if (tempIndex !== -1) {
                    this.messages.splice(tempIndex, 1)
                }
            } finally {
                this.isSending = false
                this.assistantTyping = false
            }
        },
        async analyzeLastMessage({ referenceText, apiKey, url }) {
            if (!this.sessionId) throw new Error('No active session')
            try {
                const resp = await axios.post(`http://localhost:5000/edge-case-chat/sessions/${this.sessionId}/analyze`, {
                    reference_text: referenceText,
                    api_key: apiKey,
                    url: url
                })
                // Update the last message with the analysis result
                const lastMsg = this.messages[this.messages.length - 1]
                if (lastMsg && lastMsg.role === 'assistant') {
                    lastMsg.analysis = resp.data
                }
                return resp.data
            } catch (e) {
                console.error('Failed to analyze message', e)
                throw e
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
