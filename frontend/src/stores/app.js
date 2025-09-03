import { defineStore } from 'pinia'
import axios from 'axios'
import rawModules from '../data/infocards_modules.json'

// Convert JSON into an array of test modules
export const TEST_MODULES = Object.entries(rawModules).map(([id, v]) => ({
  key: id,
  name: v.title,
  description: v.description,
  samplePrompts: v.samplePrompts || [],
}))

export const useAppStore = defineStore('app', {
  state: () => ({
    model: null,        // The single AI model (name, apiKey, url)
    isRunning: false,   // Tracks if tests are running
    testProgress: 0,    // Tracks test progress (0–100)
  }),

  getters: {
    hasModel(state) {
      return !!state.model
    },
  },

  actions: {
    // Save a new model (replaces existing one)
    saveModel({ name, apiKey, url }) {
      this.model = { name, apiKey, url }
    },

    // Run all tests with the saved model
    async runAllTests(selectedTestKeys = [], customPrompts = {}) {
      if (!this.model) {
        throw new Error("No model saved yet")
      }

      this.isRunning = true
      this.testProgress = 0

      try {
        const response = await axios.post("http://localhost:5000/run-tests", {
          model: this.model.name,
          api_key: this.model.apiKey,
          url: this.model.url,
          tests: selectedTestKeys,
          prompts: customPrompts,
        })

        return response.data
      } catch (err) {
        console.error("Failed to run tests:", err)
        throw err
      } finally {
        this.isRunning = false
        this.testProgress = 100
      }
    },
  },
})
