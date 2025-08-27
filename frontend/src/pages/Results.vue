<template>
  <!-- Results page container -->
  <div class="space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-bold text-gray-900">Results</h1>
      <!-- Tabs toggle between old and new results. v-model-style using update:active. -->
      <Tabs :active="store.activeResultsTab" @update:active="store.activeResultsTab = $event" />
    </div>

    <!-- Summary section: written for non-engineers -->
    <section class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
      <h2 class="text-lg font-semibold text-gray-900">Summary</h2>
      <!-- We display a default helpful message if no summary yet -->
      <p class="mt-2 text-sm text-gray-700">
        {{ activeResults.summary || 'Run tests from the Tests page to see summarized results here.' }}
      </p>
    </section>

    <!-- Detailed results: list of expandable ResultCards -->
    <section>
      <h2 class="text-lg font-semibold text-gray-900">Detailed</h2>
      <div class="mt-3 grid grid-cols-1 md:grid-cols-2 gap-4">
        <ResultCard
          v-for="item in activeResults.details"
          :key="item.key"
          :title="item.name"
          :score="item.score"
          :summary="item.summary"
          :technical="item.technical"
        />
      </div>
      <!-- If there are no details, show a gentle empty state -->
      <p v-if="!activeResults.details.length" class="text-sm text-gray-500 mt-2">No details yet. After a test run, module-level results will appear here.</p>
    </section>
  </div>
</template>

<script setup>
// The Results page displays two result sets (old and new). We keep which tab is active in the store
// so the choice persists when navigating around the app.
import { computed, onMounted } from 'vue'
import { useAppStore } from '../stores/app'
import Tabs from '../components/Tabs.vue'
import ResultCard from '../components/ResultCard.vue'

const store = useAppStore()

// Computed to pick the correct results object based on the active tab
const activeResults = computed(() => (store.activeResultsTab === 'old' ? store.resultsOld : store.resultsNew))

onMounted(() => {
  store.loadFromLocalStorage()
})
</script>