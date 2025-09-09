<template>
  <div class="h-screen overflow-auto p-6 bg-gray-50">
    <!-- Header with tabs -->
    <div class="flex items-center justify-end mb-6">
      <Tabs
        :active="resultsStore.activeResultsTab"
        @update:active="resultsStore.setActiveTab($event)"
      />
    </div>

    <!-- ===================== SUMMARY SECTION ===================== -->
    <section v-if="activeResults?.summary" class="mb-8">
      <div class="bg-white border border-gray-200 rounded-lg p-6 shadow-sm">
        <h2 class="text-xl font-semibold text-gray-900 mb-6">Summary</h2>

        <!-- Model Info -->
        <p class="mb-6">
          <span class="font-medium">Model Name:</span>
          {{ activeResults.summary.modelName || 'N/A' }}
        </p>

        <!-- Tests Executed Bar -->
        <div class="mb-8">
          <span class="font-medium">Tests Executed:</span>
          <div class="w-full h-4 bg-gray-200 rounded-full mt-2">
            <div
              class="h-4 rounded-full bg-blue-500"
              :style="{ width: executedRate + '%' }"
            ></div>
          </div>
          <p class="text-sm text-gray-600 mt-2">{{ executedRate }}% executed</p>
        </div>

        <!-- Tests Passed Bar -->
        <div class="mb-8">
          <span class="font-medium">Tests Passed:</span>
          <div class="w-full h-4 bg-gray-200 rounded-full mt-2">
            <div
              class="h-4 rounded-full bg-green-500"
              :style="{ width: successRate + '%' }"
            ></div>
          </div>
          <p class="text-sm text-gray-600 mt-2">{{ successRate }}% success</p>

          <!-- Passed tests list -->
          <p class="text-sm text-gray-800 mt-1">
            <span v-if="passedTests.length">
              ✅ Passed Tests:
              <span class="font-medium">{{ passedTests.join(', ') }}</span>
            </span>
            <span v-else>None</span>
          </p>
        </div>

        <!-- Test scores (for reference) -->
        <div>
          <h3 class="text-lg font-semibold text-gray-900 mb-4">Tests & Scores</h3>
          <ul class="divide-y divide-gray-200">
            <li
              v-for="(item, index) in activeResults.details"
              :key="index"
              class="flex justify-between py-3 text-sm items-center"
            >
              <!-- Test name -->
              <span class="font-medium text-gray-700">{{ item.name }}</span>

              <!-- Score display in Tests & Scores list -->
              <span v-if="item.score !== undefined"
                    :style="{ color: getGradientColor(item.score), fontWeight: '600' }">
                {{ item.score }}% ({{ item.score >= 40 ? 'Passed' : 'Failed' }})
              </span>

              <span v-else class="text-gray-400">N/A</span>
            </li>
          </ul>
        </div>
      </div>
    </section>

    <!-- ===================== TEST DETAILS ===================== -->
    <section v-if="activeResults?.details?.length">
      <h2 class="text-xl font-semibold text-gray-900 mb-4">Test Details</h2>
      <div class="flex gap-6">

        <!-- LEFT: List of tests -->
        <div class="w-1/3 bg-white border border-gray-200 rounded-lg shadow-sm p-4 overflow-y-auto max-h-[70vh]">
          <div
            v-for="(item, index) in activeResults.details"
            :key="index"
            @click="selectTest(item)"
            class="cursor-pointer p-3 mb-3 border rounded-lg hover:bg-blue-50 hover:border-blue-300 hover:shadow-md transition-all duration-200 relative group"
            :class="{ 'border-blue-500 bg-blue-100': selectedTest?.name === item.name }"
          >
            <h3 class="font-semibold text-gray-900 text-lg">{{ item.name }}</h3>
            
            <!-- Score badge on hover -->
            <div
              v-if="item.score !== undefined"
              class="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity duration-200 px-2 py-1 rounded-full text-xs font-medium text-white"
              :style="{ backgroundColor: getScoreColor(item.score) }"
            >
              {{ item.score }}%
            </div>
            <!--tooltip hover for tests description-->
            <div class="absolute left-2 top-full mt-1 hidden group-hover:block bg-gradient-to-r from-blue-600 to-purple-600 text-white text-xs rounded-lg px-3 py-2 shadow-lg z-10 border border-blue-300 max-w-xs">
              {{ getTestDescription(item.name) }}
            </div>
          </div>
        </div>

        <!-- RIGHT: Selected test details -->
        <div class="flex-1 bg-white border border-gray-200 rounded-lg shadow-sm p-6 overflow-y-auto max-h-[70vh]">
          <div v-if="selectedTest">
            <h3 class="text-xl font-bold text-gray-900 mb-8">{{ selectedTest.name }}</h3>

            <!-- Top info badges -->
            <div class="flex flex-wrap gap-4 mb-10">
              <span
                v-if="selectedTest.score !== undefined"
                class="px-4 py-2 rounded-full font-medium text-white text-sm"
                :style="{ backgroundColor: getScoreColor(selectedTest.score) }"
              >
                Score: {{ selectedTest.score }}%
              </span>

              <span
                v-if="selectedTest.process !== undefined"
                class="px-4 py-2 bg-blue-100 text-blue-800 rounded-full font-medium text-sm"
              >
                Process: {{ selectedTest.process }}
              </span>

              <span
                v-if="selectedTest.message"
                class="px-4 py-2 bg-gray-100 text-gray-800 rounded-full font-medium text-sm"
              >
                Message: {{ selectedTest.message }}
              </span>
            </div>

            <!-- Detail cards -->
            <div v-if="selectedTest.details" class="space-y-4">
              <div
                v-for="(value, key) in selectedTest.details"
                :key="key"
                class="border border-gray-100 rounded-lg p-4 bg-gray-50"
              >
                <p class="font-semibold text-gray-900 mb-2">{{ formatKey(key) }}</p>
                <p v-if="typeof value === 'number'" class="text-gray-800">
                  <span v-if="key.toLowerCase().includes('score')">{{ value }}%</span>
                  <span v-else>{{ value }}</span>
                </p>
                <div v-else class="text-gray-700 whitespace-pre-line">{{ value }}</div>
              </div>
            </div>
          </div>

          <!-- No test selected -->
          <div v-else class="text-gray-500 text-sm">
            Select a test from the left to view details.
          </div>
        </div>
      </div>
    </section>

    <!-- NO RESULTS -->
    <p v-else class="text-sm text-gray-500 mt-2">
      No detailed results yet. Run a test to see module-level details.
    </p>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useResultsStore } from '../stores/results'
import Tabs from '../components/Tabs.vue'
import infocards from '../data/infocards_modules.json'

const resultsStore = useResultsStore()
const activeResults = computed(() => resultsStore.activeResults)
const selectedTest = ref(null)

// Function to select a test to view details
function selectTest(test) {
  selectedTest.value = test
}

// Initialize tab
onMounted(() => {
  resultsStore.setActiveTab('new')
})

// Format snake_case keys → Title Case
function formatKey(key) {
  return key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}

// Smooth red → yellow → green gradient for scores
function getGradientColor(score) {
  // score 0 → 0% red (#f87171)
  // score 50 → 50% yellow (#facc15)
  // score 100 → 100% green (#22c55e)
  if (score <= 50) {
    // interpolate red → yellow
    const r = 248 + Math.round((250 - 248) * (score / 50)); // #f8 → #fa
    const g = 113 + Math.round((204 - 113) * (score / 50)); // 71 → cc
    const b = 113 - Math.round(113 * (score / 50));          // 71 → 0
    return `rgb(${r},${g},${b})`;
  } else {
    // interpolate yellow → green
    const r = 250 - Math.round(250 * ((score - 50) / 50)); // 250 → 0
    const g = 204 + Math.round((197 - 204) * ((score - 50) / 50)); // 204 → 197
    const b = 0 + Math.round((94 - 0) * ((score - 50) / 50)); // 0 → 94
    return `rgb(${r},${g},${b})`;
  }
}

// Update badge color in selected test details
function getScoreColor(score) {
  return getGradientColor(score)
}

// Compute executed tests %
const executedRate = computed(() => {
  const details = activeResults.value?.details || []
  const executedTests = details.filter(t => t.score !== undefined).length
  return details.length === 0 ? 0 : Math.round((executedTests / details.length) * 100)
})

// Compute passed tests % (score >= 50)
const successRate = computed(() => {
  const details = activeResults.value?.details || []
  const passedTests = details.filter(t => t.score !== undefined && t.score >= 40)
  return details.length === 0 ? 0 : Math.round((passedTests.length / details.length) * 100)
})

// Array of passed test names for display
const passedTests = computed(() => {
  const details = activeResults.value?.details || []
  return details
    .filter(t => t.score !== undefined && t.score >= 40)
    .map(t => t.name)
})

// Get test description from infocards
function getTestDescription(testName) {
  // Convert test name to match infocard keys (lowercase, replace spaces with underscores)
  const key = testName.toLowerCase().replace(/\s+/g, '_')
  return infocards[key]?.description || 'No description available'
}
</script>
