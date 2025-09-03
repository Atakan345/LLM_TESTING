<template>
  <!-- Progress bar container with background track -->
  <div class="w-full h-3 bg-gray-200 rounded-full overflow-hidden" role="progressbar" :aria-valuenow="value" aria-valuemin="0" aria-valuemax="100">
    <!-- The inner bar width reflects the progress percentage -->
    <div class="h-full bg-primary transition-all" :style="{ width: `${Math.max(0, Math.min(100, value))}%` }"></div>
  </div>
</template>

<script setup>
// A lightweight progress bar. 'value' is a number from 0 to 100.
const props = defineProps({
  value: { type: Number, default: 0 },
})
</script>