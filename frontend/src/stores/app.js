// Import Pinia store functionality
import { defineStore } from 'pinia'

// Import Axios for making HTTP requests to backend
import axios from 'axios'

// Import JSON data for test modules
import rawModules from '../data/infocards_modules.json'

// Import the results store to update test results
import { useResultsStore } from './results'

// Convert JSON into an array of test modules
// Each module has key, name, description, and optional sample prompts
export const TEST_MODULES = Object.entries(rawModules).map(([id, v]) => ({
  key: id,                        // Unique key for the module
  name: v.title,                   // Display name/title of the test module
  description: v.description,      // Short description
  samplePrompts: v.samplePrompts || [], // Example prompts if available

}))

// Keys of tests that can auto-prefill/fallback using samplePrompts
export const DEFAULTABLE_KEYS = new Set(
  TEST_MODULES
    .filter(m => Array.isArray(m.samplePrompts) && m.samplePrompts.length > 0)
    .map(m => m.key)
)

// Define the main application store
export const useAppStore = defineStore('app', {
  state: () => ({
    model: null,        // Stores the currently selected AI model (name, apiKey, url)
    isRunning: false,   // Tracks whether tests are currently running
    testProgress: 0,    // Tracks progress of tests (0-100%)
  }),

  getters: {
    // Check if a model is selected
    hasModel(state) {
      return !!state.model
    },
  },

  actions: {
    // Save a new model; replaces any existing model
    saveModel({ name, apiKey, url }) {
      this.model = { name, apiKey, url } // Store model info
    },

    // Run all selected tests using the saved model
    async runAllTests(selectedTestKeys = [], customPrompts = {}) {
      // Throw an error if no model is saved
      if (!this.model) {
        throw new Error("No model saved yet")
      }

      // Access the results store to update test results
      const resultsStore = useResultsStore()

      // Start running tests
      this.isRunning = true
      this.testProgress = 0
      const keys = selectedTestKeys.length ? selectedTestKeys : TEST_MODULES.map(m => m.key)
      resultsStore.clearResults()

      try {
        // Build prompts: use user input; if empty and key in DEFAULTABLE_KEYS use samplePrompts[0]
        const moduleByKey = Object.fromEntries(TEST_MODULES.map(m => [m.key, m]))
        const effectivePrompts = {}
        for (const k of keys) {
          const userVal = (customPrompts?.[k] || "").trim()
          if (userVal) {
            effectivePrompts[k] = userVal
          } else if (DEFAULTABLE_KEYS.has(k)) {
            const mod = moduleByKey[k]
            const defVal = Array.isArray(mod?.samplePrompts) && mod.samplePrompts.length > 0 ? mod.samplePrompts[0] : ""
            effectivePrompts[k] = defVal
          } else {
            effectivePrompts[k] = ""
          }
        }

        // Send a POST request to the backend with model info and selected tests
        const response = await axios.post("http://localhost:5000/run-tests", {
          model: this.model.name,       // Name of the AI model
          api_key: this.model.apiKey,   // API key for the model
          url: this.model.url,          // Optional backend URL
          tests: keys,      // Array of test keys to run
          prompts: effectivePrompts,       // Optional custom prompts with fallbacks
        })

        // If backend returned results, update the results store
        if (response.data?.results) {
          resultsStore.setResults(response.data.results)
        }

        // Return raw response data in case frontend needs it
        return response.data
      } catch (err) {
        // Log any errors that occurred during the test run
        console.error("Failed to run tests:", err)
        throw err
      } finally {
        // Always update state to indicate tests have finished
        this.isRunning = false
        this.testProgress = 100
      }
    }
  },
})
