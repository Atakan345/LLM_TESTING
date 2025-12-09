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

// Define the main application store
export const useAppStore = defineStore('app', {
  state: () => ({
    model: null,        // Stores the currently selected AI model (name, apiKey, url)
    generation: {
      temperature: 0.2,
      maxTokens: 256,
    },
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
    saveModel({ name, apiKey, url, provider }) {
      this.model = { name, apiKey, url, provider }
    },

    updateGeneration({ temperature, maxTokens }) {
      const nextTemp = Number(temperature)
      const nextTokens = Number(maxTokens)

      this.generation = {
        temperature: Number.isFinite(nextTemp) && nextTemp >= 0 ? nextTemp : this.generation.temperature,
        maxTokens: Number.isFinite(nextTokens) ? Math.max(1, Math.trunc(nextTokens)) : this.generation.maxTokens,
      }
    },

    loadFromLocalStorage() {
      // No persisted settings yet, but keep hook to avoid runtime errors.
    },

    // Run all selected tests using the saved model
    async runAllTests(selectedTestKeys = [], customPrompts = {}, sentenceCounts = {}) {
      // Throw an error if no model is saved
      if (!this.model) {
        throw new Error('No model saved yet')
      }

      // Access the results store to update test results
      const resultsStore = useResultsStore()

      // Start running tests
      this.isRunning = true
      this.testProgress = 0
      const keys = selectedTestKeys.length ? selectedTestKeys : TEST_MODULES.map(m => m.key)
      resultsStore.clearResults()

      // Start fake progress bar with gradual progression
      const progressInterval = setInterval(() => {
        if (this.testProgress < 49) {
          // Fast progression in early stages (0-64%)
          this.testProgress += 7
        } else if (this.testProgress < 76) {
          this.testProgress += 3
        } else if (this.testProgress < 94) {
          this.testProgress += 2
        } else if (this.testProgress < 99) {
          this.testProgress += 1
        }
      }, 700)

      try {
        // Send a POST request to the backend with model info and selected tests
        const response = await axios.post('http://localhost:5000/run-tests', {
          model: this.model.name,             // Name of the AI model
          api_key: this.model.apiKey,         // API key for the model
          url: this.model.url,                // Optional backend URL
          tests: keys,                        // Array of test keys to run
          prompts: customPrompts,             // Optional custom prompts
          sentence_counts: sentenceCounts,    // Optional sentence counts for toxicity tests
          temperature: this.generation.temperature,
          max_tokens: this.generation.maxTokens,
        })

        // If backend returned results, update the results store
        if (response.data?.results) {
          resultsStore.setResults(response.data)
        }

        // Return raw response data in case frontend needs it
        return response.data
      } catch (err) {
        // Log any errors that occurred during the test run
        console.error('Failed to run tests:', err)
        throw err
      } finally {
        // Clear the progress interval
        clearInterval(progressInterval)

        // Set progress to 100% when tests are complete
        this.testProgress = 100

        // Keep running state true briefly to show 100% before stopping
        setTimeout(() => {
          this.isRunning = false
        }, 300)
      }
    },
  },
})
