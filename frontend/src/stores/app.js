import axios from 'axios'
import { defineStore } from 'pinia'
import rawModules from '../data/infocards_modules.json'
import { useResultsStore } from './results'

// Utility
function generateId(prefix = 'id') {
  return `${prefix}_${Math.random().toString(36).slice(2, 9)}`
}

// TEST_MODULES
export const TEST_MODULES = Object.entries(rawModules).map(([id, v]) => ({
  key: id,
  name: v.title,
  description: v.description,
  samplePrompts: v.samplePrompts || [],
}))

export const useAppStore = defineStore('app', {
  state: () => ({
    models: [],
    selectedModelId: null,
    isRunning: false,
    testProgress: 0,
  }),
  getters: {
    selectedModel(state) {
      return state.models.find(m => m.id === state.selectedModelId) || null
    },
  },
  actions: {
    addModel(model) {
      const withId = { ...model, id: model.providerId || model.id }
      this.models.push(withId)
      if (!this.selectedModelId) this.selectedModelId = withId.id
    },
    deleteModel(id) {
      this.models = this.models.filter(m => m.id !== id)
      if (this.selectedModelId === id) {
        this.selectedModelId = this.models[0]?.id || null
      }
    },
    selectModel(id) {
      this.selectedModelId = id
    },
    async runAllTests(selectedTestKeys = [], customPrompts = {}) {
      const resultsStore = useResultsStore()
      this.isRunning = true
      this.testProgress = 0

      const keys = selectedTestKeys.length ? selectedTestKeys : TEST_MODULES.map(m => m.key)
      resultsStore.clearResults()

      try {
        const response = await axios.post("http://localhost:5000/run-tests", {
          model: this.selectedModel.providerId,
          api_key: this.selectedModel.apiKey,
          tests: keys,
          prompts: customPrompts
        })

        if (response.data?.results) {
          resultsStore.setResults(response.data.results)
        }
      } catch (err) {
        console.error("Failed to run tests:", err)
      } finally {
        this.isRunning = false
        this.testProgress = 100
      }
    },
  },
})
