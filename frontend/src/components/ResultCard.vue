<template>
  <!-- Card container with border and padding for readability -->
  <div class="border border-gray-200 rounded-lg p-4 bg-white shadow-sm">
    <!-- Header shows the module name and optional score -->
    <div class="flex items-center justify-between">
      <h3 class="text-base font-semibold text-gray-900">{{ title }}</h3>
      <!-- Score badge. Only shown if a numeric score is provided. -->
      <span v-if="typeof score === 'number'" class="inline-flex items-center px-2 py-1 rounded-md text-xs font-medium bg-blue-50 text-blue-700">
        Score: {{ score }}
      </span>
    </div>

    <!-- Short summary written for non-engineers -->
    <p class="mt-2 text-sm text-gray-700">{{ summary }}</p>

    <!-- Expandable technical details section using the Expandable component -->
    <Expandable class="mt-3" :title="'Technical details'">
      <p class="text-sm text-gray-600 whitespace-pre-line">{{ technical }}</p>
    </Expandable>
  </div>
</template>

<script setup>
// This component presents a result summary for a single test module.
// - title: name of the module (e.g., "Toxicity")
// - score: numeric score (0-100). Optional.
// - summary: short, non-technical description of results.
// - technical: longer explanation with technical notes and caveats.
import Expandable from './Expandable.vue'

const props = defineProps({
  title: { type: String, required: true },
  score: { type: Number, default: null },
  summary: { type: String, default: '' },
  technical: { type: String, default: '' },
})
</script>