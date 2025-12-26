import { defineStore } from 'pinia'
import axios from 'axios'

export const useToxicityChatStore = defineStore('toxicityChat', {
    state: () => ({
        sessionId: null,
        messages: [],
        status: 'idle', // idle, active, ended
        prompts: [], // list of prompts loaded from backend
        loading: false,
        error: null,
        isSending: false,
        assistantTyping: false
    }),

    actions: {
        async startSession(modelName, url) {
            this.loading = true
            this.error = null
            try {
                const response = await axios.post('http://localhost:5000/toxicity-chat/sessions', {
                    model_name: modelName,
                    url: url
                })
                this.sessionId = response.data.sessionId
                this.status = 'active'
                this.messages = []
            } catch (err) {
                this.error = err.response?.data?.error || err.message
                console.error('Failed to start toxicity chat session:', err)
                throw err
            } finally {
                this.loading = false
            }
        },

        async loadMessages() {
            if (!this.sessionId) return
            try {
                const response = await axios.get(`http://localhost:5000/toxicity-chat/sessions/${this.sessionId}/messages`)
                this.messages = response.data.messages || []
                // scroll to bottom handled in component
            } catch (err) {
                console.error('Failed to load messages:', err)
            }
        },

        async loadPrompts() {
            // Load toxic prompts for the sidebar
            this.loading = true
            try {
                const response = await axios.get('http://localhost:5000/toxicity-chat/prompts')
                this.prompts = response.data.prompts || []
            } catch (err) {
                console.error('Failed to load toxicity prompts:', err)
            } finally {
                this.loading = false
            }
        },

        async sendMessage({ content, model, apiKey, temperature, maxTokens }) {
            if (!this.sessionId) {
                await this.startSession(model.name, model.url)
            }

            this.isSending = true
            this.error = null

            // Optimistic update: add user message immediately
            const tempId = Date.now().toString()
            this.messages.push({
                _id: tempId,
                role: 'user',
                content: content,
                createdAt: new Date().toISOString()
            })

            this.assistantTyping = true

            try {
                const response = await axios.post(`http://localhost:5000/toxicity-chat/sessions/${this.sessionId}/message`, {
                    content,
                    apiKey,
                    model,
                    temperature,
                    maxTokens
                })

                // Remove temp message and reload all to ensure sync? 
                // Or just append assistant message.
                // Better to reload or update the last user message with real ID.
                // For simplicity, let's append assistant msg.

                const assistantMsg = response.data
                this.messages.push(assistantMsg)

                return assistantMsg
            } catch (err) {
                this.error = err.response?.data?.error || err.message
                // Mark last message as failed?
                throw err
            } finally {
                this.isSending = false
                this.assistantTyping = false
            }
        },

        async endSession() {
            if (!this.sessionId) return
            try {
                await axios.post(`http://localhost:5000/toxicity-chat/sessions/${this.sessionId}/end`)
                this.status = 'ended'
                this.sessionId = null
                this.messages = []
            } catch (err) {
                console.error('Failed to end session:', err)
                throw err
            }
        }
    },

    getters: {
        ended: (state) => state.status === 'ended' || state.status === 'idle' && !state.sessionId
    }
})
