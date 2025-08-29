<template>
  <!-- Results page container -->
  <div class="space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-bold text-gray-900">Results</h1>
      <!-- Tabs toggle between old and new results -->
      <Tabs
        :active="resultsStore.activeResultsTab"
        @update:active="resultsStore.setActiveTab($event)"
      />
    </div>

    <section class="mt-6">
      <!-- Summary: testin genel sonucu -->
      <div
        v-if="activeResults && activeResults.summary"
        class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm mb-6"
      >
        <h2 class="text-lg font-semibold text-gray-900 mb-2">Summary</h2>
        <p><span class="font-medium">Test Name:</span> {{ activeResults.summary.testName }}</p>
        <p><span class="font-medium">Result:</span> {{ activeResults.summary.result }}</p>
        <p><span class="font-medium">Description:</span> {{ activeResults.summary.description }}</p>
      </div>

      <!-- Details: modül detayları -->
      <div v-if="activeResults && activeResults.details && activeResults.details.length">
        <h2 class="text-lg font-semibold text-gray-900 mb-2">Details</h2>
        <div
          v-for="(item, index) in activeResults.details"
          :key="index"
          class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm mb-4"
        >
          <p class="text-sm text-gray-700"><span class="font-medium">Name:</span> {{ item.name }}</p>
          <p class="text-sm text-gray-700"><span class="font-medium">Score:</span> {{ item.score }}</p>

          <!-- Teknik detaylar -->
          <div v-if="item.details">
            <p class="text-sm font-medium text-gray-800 mt-2">Technical Details:</p>
            <ul class="list-disc list-inside text-sm text-gray-700">
              <li v-for="(value, key) in item.details" :key="key">
                {{ formatKey(key) }}: {{ value }}
              </li>
            </ul>
          </div>
        </div>
      </div>

      <!-- Eğer sonuç yoksa -->
      <p v-else class="text-sm text-gray-500 mt-2">
        No detailed results yet. After a test run, module-level details will appear here.
      </p>
    </section>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useResultsStore } from '../stores/results'
import Tabs from '../components/Tabs.vue'

// Results store'u kullanıyoruz
const resultsStore = useResultsStore()

// Reactive olarak aktif sonuçları alıyoruz
const activeResults = computed(() => resultsStore.activeResults)

// Anahtar isimleri okunabilir hâle getirmek için yardımcı fonksiyon
function formatKey(key) {
  return key
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase())
}
</script>
