import { defineStore } from 'pinia'

export const useResultsStore = defineStore('results', {
  state: () => ({
    resultsOld: { summary: null, details: [] },
    resultsNew: { summary: null, details: [] },
    activeResultsTab: 'new',
  }),
  getters: {
    activeResults(state) {
      return state.activeResultsTab === 'old'
        ? state.resultsOld
        : state.resultsNew
    },
  },
  actions: {
    setResults(payload) {
      const rawResults = payload.results || {}

      // Convert backend object keyed by test name into array for details
      const detailsArray = Object.values(rawResults).map(r => ({
        name: r.summary.test || "Unknown Test",
        score: r.summary.score || 0,
        process: r.summary.process ?? false,
        message: r.summary.message || "N/A",
        details: r.details || {},
      }))

      const testNames = detailsArray.map(d => d.name).join(", ")
      // Summary: all passed if all messages are "successed"
      const allPassed = detailsArray.every(d => d.message === "successed")

      this.resultsNew = {
        summary: {
          testName: testNames || "Unknown Test",
          result: allPassed ? "Passed ✅" : "Failed ❌",
          description: `Results for model: ${payload.model || "Unknown"}`,
        },
        details: detailsArray,
      }
    },
    clearResults() {
      this.resultsNew = { summary: null, details: [] }
    },
    setActiveTab(tab) {
      this.activeResultsTab = tab
    },
  },
})
