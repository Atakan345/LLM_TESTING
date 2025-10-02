import { defineStore } from 'pinia'

// Define the results store
export const useResultsStore = defineStore('results', {
  state: () => ({
    resultsOld: { summary: null, details: [] }, // Store for old test results
    resultsNew: { summary: null, details: [] }, // Store for new test results
    activeResultsTab: 'new',                     // Tracks which tab is active
  }),

  getters: {
    // Return the currently active results based on tab
    activeResults(state) {
      return state.activeResultsTab === 'old'
        ? state.resultsOld
        : state.resultsNew
    },
  },

  actions: {
    // Set the results in the store
    setResults(payload) {
      // Log the payload coming in to check backend and frontend data
      console.log("Payload received in setResults:", payload)

      const rawResults = payload.results || {}

      // Convert backend object keyed by test name into array for details
      const detailsArray = Object.values(rawResults).map(r => ({
        name: r.summary?.test || "Unknown Test",
        score: r.summary?.score || 0,
        process: r.summary?.process ?? false,
        message: r.summary?.message || "N/A",
        details: r.details || {},
        model: r.summary?.model || "Unknown",
        summary: r.summary || {},
      }))

      // Split into passed and failed arrays
      const passed = detailsArray
        .filter(d => d.message?.toLowerCase().includes("success"))
        .map(d => d.name)

      const failed = detailsArray
        .filter(d => !d.message?.toLowerCase().includes("success"))
        .map(d => d.name)

      // Since there’s only one model, just grab it from the first detail
      const modelName = detailsArray[0]?.model || "Unknown"

      // Update the new results store
      this.resultsNew = {
        summary: {
          modelName: modelName,
          passed,
          failed,
        },
        details: detailsArray,
      }

      // Log the store after setting results to confirm
      console.log("Updated resultsNew in store:", this.resultsNew)
    },

    // Clear new results
    clearResults() {
      this.resultsNew = { summary: null, details: [] }
    },

    // Switch between old and new results tab
    setActiveTab(tab) {
      this.activeResultsTab = tab
    },
  },
})
