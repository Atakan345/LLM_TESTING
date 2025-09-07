<template>
  <div class="h-screen overflow-auto p-6 bg-gray-50">
    <!-- Header -->
    <div class="flex items-center justify-between mb-6">
      <h1 class="text-2xl font-bold text-gray-900">Results</h1>
      <Tabs
        :active="resultsStore.activeResultsTab"
        @update:active="resultsStore.setActiveTab($event)"
      />
    </div>

    <!-- SUMMARY SECTION -->
    <section v-if="activeResults?.summary" class="mb-8">
      <div class="bg-white border border-gray-200 rounded-lg p-6 shadow-sm">
        <h2 class="text-xl font-semibold text-gray-900 mb-4">Summary</h2>

        <!-- Model name -->
        <p class="mb-2">
          <span class="font-medium">Model Name:</span> {{ activeResults.summary.modelName || 'N/A' }}
        </p>

        <!-- Passed and failed results -->
        <p class="mb-2">
          <span class="font-medium">Passed:</span> 
          {{ activeResults.summary.passed?.join(', ') || 'None' }}
        </p>
        <p class="mb-2">
          <span class="font-medium">Failed:</span> 
          {{ activeResults.summary.failed?.join(', ') || 'None' }}
        </p>

        <!-- Tests execution rate visualization -->
        <div class="mt-4">
          <span class="font-medium">Tests Executed:</span>
          <div class="w-full h-4 bg-gray-200 rounded-full mt-1">
            <div
              class="h-4 bg-green-500 rounded-full"
              :style="{ width: successRate + '%' }"
            ></div>
          </div>
          <p class="text-sm text-gray-600 mt-1">{{ successRate }}% executed</p>
        </div>

      </div>
    </section>

    <!-- TEST CARDS SECTION -->
    <section v-if="activeResults?.details?.length">
      <h2 class="text-xl font-semibold text-gray-900 mb-4">Test Details</h2>

      <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6">
        <!-- Loop through each test -->
        <div
          v-for="(item, index) in activeResults.details"
          :key="index"
          class="bg-white border border-gray-200 rounded-lg shadow-sm p-4 flex flex-col justify-between"
        >
          <!-- Top: test name and score -->
          <div>
            <h3 class="font-semibold text-gray-900 text-lg">{{ item.name }}</h3>
            <p class="text-sm text-gray-700 mt-1">
              Score: <span class="font-medium">{{ item.score }}</span>
            </p>
          </div>

          <!-- Bottom: collapsible details -->
          <div class="mt-4">
            <button
              @click="toggleDetails(index)"
              class="flex items-center justify-between w-full text-blue-600 hover:text-blue-800 font-medium focus:outline-none"
            >
              <span>Details</span>
              <svg
                :class="{ 'rotate-180': openDetails[index] }"
                class="w-4 h-4 transform transition-transform"
                fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"
              >
                <path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"></path>
              </svg>
            </button>

            <div v-if="openDetails[index]" class="mt-2 text-sm text-gray-700">
              <p v-if="item.process"><strong>Process:</strong> {{ item.process }}</p>
              <p v-if="item.message"><strong>Message:</strong> {{ item.message }}</p>
              <ul v-if="item.details" class="list-disc list-inside mt-1">
                <li v-for="(value, key) in item.details" :key="key">
                  {{ formatKey(key) }}: {{ value }}
                </li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- No results message -->
    <p v-else class="text-sm text-gray-500 mt-2">
      No detailed results yet. Run a test to see module-level details.
    </p>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useResultsStore } from '../stores/results'
import Tabs from '../components/Tabs.vue'

const resultsStore = useResultsStore()

// Open/collapse details per card
const openDetails = ref({})

// Toggle function for collapsible details
function toggleDetails(index) {
  openDetails.value[index] = !openDetails.value[index]
}

// Ensure 'new' tab is active when page loads
onMounted(() => {
  resultsStore.setActiveTab('new')
})

// Active results
const activeResults = computed(() => resultsStore.activeResults)

// Success rate percentage calculation
const successRate = computed(() => {
  const summary = activeResults.value?.summary
  const passed = summary?.passed?.length || 0
  const failed = summary?.failed?.length || 0
  const total = passed + failed
  return total === 0 ? 0 : Math.round((passed / total) * 100)
})

// Format keys nicely
function formatKey(key) {
  return key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}
</script>
