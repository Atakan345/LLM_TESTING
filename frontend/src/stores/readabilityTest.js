import { defineStore } from 'pinia'
import axios from 'axios'

export const useReadabilityTestStore = defineStore('readabilityTest', {
  state: () => ({
    steps: [],
    history: [],
    running: false,
    error: null,
    currentIndex: -1,
  }),
  actions: {
    reset() {
      this.steps = []
      this.history = []
      this.error = null
      this.currentIndex = -1
    },
    async runSequence({ prompts, model, apiKey, temperature, maxTokens }) {
      if (!Array.isArray(prompts) || prompts.length === 0) {
        this.error = 'Hiç prompt seçilmedi.'
        return
      }
      if (!model?.name || !model?.url || !apiKey) {
        this.error = 'Model bilgisi eksik.'
        return
      }

      this.reset()
      this.running = true

      try {
        for (let i = 0; i < prompts.length; i += 1) {
          const prompt = prompts[i]
          const step = {
            prompt,
            answer: '',
            readability: null,
            status: 'loading',
          }
          this.steps.push(step)
          this.currentIndex = i

          const payload = {
            prompt,
            history: this.history,
            model: model.name,
            url: model.url,
            api_key: apiKey,
            temperature,
            max_tokens: maxTokens,
          }

          try {
            const resp = await axios.post('http://localhost:5000/readability/test-step', payload)
            this.history = resp.data.history || []
            step.answer = resp.data.answer || ''
            step.readability = resp.data.readability || {}
            step.status = 'done'
          } catch (err) {
            step.status = 'error'
            const message = err?.response?.data?.error || err?.message || 'Adım başarısız oldu'
            this.error = message
            throw err
          }
        }
      } catch (err) {
        // error already saved
      } finally {
        this.running = false
        this.currentIndex = -1
      }
    },
  },
})
