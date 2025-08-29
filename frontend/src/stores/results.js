// stores/results.js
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

      // summary kısmını objeye çeviriyoruz
      this.resultsNew = {
        summary: {
          testName: payload.testName || "Unknown Test",
          result: payload.result || "N/A",
          description: `Results for model: ${payload.model}`,
        },
        details: Object.values(rawResults).map(r => ({
          name: r.test,
          score: r.summary?.score || 0,
          details: r.details || {},
        })),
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
