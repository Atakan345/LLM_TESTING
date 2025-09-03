<template>
  <!-- Expandable section with header button that toggles visibility of the content slot -->
  <div class="border border-gray-200 rounded-md">
    <button
      type="button"
      class="w-full flex items-center justify-between px-3 py-2 text-left text-sm font-medium text-gray-800 hover:bg-gray-50"
      @click="isOpen = !isOpen"
      :aria-expanded="isOpen"
    >
      <span>{{ title }}</span>
      <!-- Chevron rotates when the section is open -->
      <svg
        class="h-4 w-4 transition-transform"
        :class="isOpen ? 'rotate-180' : ''"
        fill="none"
        viewBox="0 0 24 24"
        stroke="currentColor"
      >
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
      </svg>
    </button>

    <!-- The collapsible content -->
    <transition name="exp">
      <div v-if="isOpen" class="px-3 pb-3">
        <slot />
      </div>
    </transition>
  </div>
</template>

<script setup>
// A simple collapsible container. It receives a 'title' prop for the header.
// Clicking the header toggles isOpen to show/hide the content slot.
import { ref } from 'vue'

const props = defineProps({
  title: { type: String, default: 'Details' },
})

const isOpen = ref(false)
</script>

<style scoped>
/* Expand/collapse subtle transition */
.exp-enter-active, .exp-leave-active { transition: all 0.12s ease; }
.exp-enter-from, .exp-leave-to { opacity: 0; transform: translateY(-2px); }
</style>