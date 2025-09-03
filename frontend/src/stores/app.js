import { defineStore } from 'pinia'
import axios from 'axios'
import rawModules from '../data/infocards_modules.json'

// TEST_MODULES is an array of test module objects with key, name, description, and sample prompts
// Loaded from the JSON file in /data
export const TEST_MODULES = Object.entries(rawModules).map(([id, v]) => ({
  key: id,
  name: v.title,
  description: v.description,
  samplePrompts: v.samplePrompts || [],
}))

// Pinia store for the app
export const useAppStore = defineStore('app', {
  state: () => ({
    // Single AI model object: name, API key, optional URL
    model: { name: '', apiKey: '', url: '' },
    isRunning: false,      // Flag for UI: tests are running
    testProgress: 0,       // Numeric progress for progress bar
  }),
  actions: {
    // Set model data from Sidebar input
    setModel({ name, apiKey, url }) {
      this.model = { name, apiKey, url }
    },

    // Run selected tests by sending model info and prompts to backend
    async runAllTests(selectedTestKeys = [], customPrompts = {}) {
      this.isRunning = true      // start running
      this.testProgress = 0

      try {
        // POST request to backend
        // The backend expects: model name, API key, optional URL, selected test keys, and custom prompts
        const response = await axios.post("http://localhost:5000/run-tests", {
          model: this.model.name,
          api_key: this.model.apiKey,
          url: this.model.url,
          tests: selectedTestKeys,
          prompts: customPrompts,
        })

        // Return backend results to component
        return response.data

      } catch (err) {
        console.error("Failed to run tests:", err)
        throw err     // re-throw for the component to handle
      } finally {
        this.isRunning = false
        this.testProgress = 100
      }
    },
  },
})
