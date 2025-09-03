<template>
  <!-- Tab controls rendered as two buttons -->
  <div class="inline-flex rounded-md border border-gray-200 overflow-hidden">
    <!-- Button for the 'old' tab -->
    <button
      type="button"
      class="px-3 py-2 text-sm font-medium transition-colors"
      :class="active === 'old' ? 'bg-primary text-white' : 'bg-white text-gray-700 hover:bg-gray-50'"
      @click="$emit('update:active', 'old')"
    >
      Old
    </button>
    <!-- Button for the 'new' tab -->
    <button
      type="button"
      class="px-3 py-2 text-sm font-medium transition-colors border-l border-gray-200"
      :class="active === 'new' ? 'bg-primary text-white' : 'bg-white text-gray-700 hover:bg-gray-50'"
      @click="$emit('update:active', 'new')"
    >
      New
    </button>
  </div>
</template>

<script setup>
// Simple controlled Tabs component.
// - active: current active tab name ('old' or 'new')
// - Emits 'update:active' to notify the parent to change the active tab
const props = defineProps({
  active: { type: String, default: 'new' },
})

defineEmits(['update:active'])
</script>