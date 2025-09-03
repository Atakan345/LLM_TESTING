<template>
  <div class="h-screen overflow-auto p-6 bg-gray-50">
    <div class="space-y-6">
      <div class="flex items-center justify-between">
        <h1 class="text-xl font-bold text-gray-900">Results</h1>
        <Tabs
          :active="resultsStore.activeResultsTab"
          @update:active="resultsStore.setActiveTab($event)"
        />
      </div>

      <section class="mt-6">
        <!-- Summary -->
        <div
          v-if="activeResults?.summary"
          class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm mb-6"
        >
          <h2 class="text-lg font-semibold text-gray-900 mb-2">Summary</h2>
          <p><span class="font-medium">Test Name:</span> {{ activeResults.summary.testName }}</p>
          <p><span class="font-medium">Result:</span> {{ activeResults.summary.result }}</p>
          <p><span class="font-medium">Description:</span> {{ activeResults.summary.description }}</p>
        </div>

        <!-- Details -->
        <div v-if="activeResults?.details?.length">
          <h2 class="text-lg font-semibold text-gray-900 mb-2">Details</h2>
          <div
            v-for="(item, index) in activeResults.details"
            :key="index"
            class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm mb-4"
          >
            <p class="text-sm text-gray-700"><strong>Name:</strong> {{ item.name }}</p>
            <p class="text-sm text-gray-700"><strong>Score:</strong> {{ item.score }}</p>

            <div v-if="item.process !== undefined || item.message || item.details">
              <p class="text-sm font-medium text-gray-800 mt-2">Technical Details:</p>
              <ul class="list-disc list-inside text-sm text-gray-700">
                <li v-if="item.process !== undefined"><strong>Process:</strong> {{ item.process }}</li>
                <li v-if="item.message"><strong>Message:</strong> {{ item.message }}</li>
                <li v-for="(value, key) in item.details" :key="key">
                  {{ formatKey(key) }}: {{ value }}
                </li>
              </ul>
            </div>
          </div>
        </div>

        <!-- No results -->
        <p v-else class="text-sm text-gray-500 mt-2">
          No detailed results yet. Run a test to see module-level details.
        </p>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useResultsStore } from '../stores/results'
import Tabs from '../components/Tabs.vue'

const resultsStore = useResultsStore()

// Make sure active tab is 'new' when page loads
onMounted(() => {
  resultsStore.setActiveTab('new')
})

// Compute active results from store
const activeResults = computed(() => resultsStore.activeResults)

function formatKey(key) {
  return key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}
</script>
