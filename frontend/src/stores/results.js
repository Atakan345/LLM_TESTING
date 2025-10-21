import { defineStore } from 'pinia'
import axios from 'axios'

function normalizeRun(raw) {
  if (!raw) return null

  const view = raw.view || {}
  const normalizedView = {
    summary: view.summary || null,
    details: Array.isArray(view.details) ? view.details : [],
  }

  return {
    id: raw.id ?? null,
    createdAt: raw.created_at ?? raw.createdAt ?? null,
    model: raw.model ?? normalizedView.summary?.modelName ?? 'Unknown',
    tests: Array.isArray(raw.tests) ? raw.tests : [],
    view: normalizedView,
  }
}

// Define the results store
export const useResultsStore = defineStore('results', {
  state: () => ({
    resultsNew: { summary: null, details: [] }, // Store for newest test results
    resultsHistory: [],                        // Array of previous runs (normalized)
    historyLoaded: false,                      // Tracks whether history has been fetched
    activeResultsTab: 'new',                   // Tracks which tab is active
  }),

  getters: {
    historyRuns(state) {
      return state.resultsHistory
    },
  },

  actions: {
    // Set the results in the store
    setResults(payload) {
      console.log('Payload received in setResults:', payload)

      const rawResults = payload.results || {}

      // Convert backend object keyed by test name into array for details
      const detailsArray = Object.values(rawResults).map((r) => ({
        name: r.summary?.test || 'Unknown Test',
        score: r.summary?.score ?? 0,
        process: r.summary?.process ?? false,
        message: r.summary?.message || 'N/A',
        details: r.details || {},
        model: r.summary?.model || 'Unknown',
        summary: r.summary || {},
      }))

      // Split into passed and failed arrays
      const passed = detailsArray
        .filter((d) => d.message?.toLowerCase().includes('success'))
        .map((d) => d.name)

      const failed = detailsArray
        .filter((d) => !d.message?.toLowerCase().includes('success'))
        .map((d) => d.name)

      const modelName = detailsArray[0]?.model || 'Unknown'

      // Update the new results store
      this.resultsNew = {
        summary: {
          modelName,
          passed,
          failed,
        },
        details: detailsArray,
      }

      console.log('Updated resultsNew in store:', this.resultsNew)

      const saved = payload.saved_result
      if (saved?.view) {
        this.upsertHistoryRun(saved)
      }
    },

    // Clear new results
    clearResults() {
      this.resultsNew = { summary: null, details: [] }
    },

    upsertHistoryRun(rawRun) {
      const normalized = normalizeRun(rawRun)
      if (!normalized) return

      const existingIndex = this.resultsHistory.findIndex((run) => run.id && run.id === normalized.id)
      if (existingIndex >= 0) {
        this.resultsHistory.splice(existingIndex, 1, normalized)
      } else {
        this.resultsHistory.unshift(normalized)
      }

      this.historyLoaded = true
    },

    async fetchHistory(limit = 0) {
      try {
        const params = {}
        if (limit !== undefined && limit !== null) {
          params.limit = limit
        }
        const response = await axios.get('http://localhost:5000/results/history', {
          params,
        })
        const runs = Array.isArray(response.data?.results) ? response.data.results : []
        this.resultsHistory = runs
          .map((run) => normalizeRun(run))
          .filter((run) => run !== null)
        this.historyLoaded = true
      } catch (err) {
        console.error('Failed to fetch history:', err)
        this.historyLoaded = true
        this.resultsHistory = this.resultsHistory || []
      }
    },

    // Switch between old and new results tab
    async setActiveTab(tab) {
      this.activeResultsTab = tab
      if (tab === 'old' && !this.historyLoaded) {
        await this.fetchHistory()
      }
    },
  },
})
