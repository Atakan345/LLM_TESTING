<template>
  <!-- Full-height container -->
  <div class="flex-1 flex items-center justify-center overflow-hidden">
    <!-- Big card -->
    <div class="w-full max-w-4xl bg-white border border-gray-200 rounded-lg p-8 shadow-sm flex flex-col h-full">
      
      <!-- Back button -->
      <button
        class="text-sm text-gray-600 hover:underline mb-4 self-start"
        @click="goBack"
      >
        ← Back to Info
      </button>

      <!-- If module exists -->
      <template v-if="detail">
        <h1 class="text-2xl font-bold text-gray-900">{{ detail.title }}</h1>
        <p class="mt-2 text-sm text-gray-700">{{ detail.description }}</p>

        <!-- Scrollable details area -->
        <div
          class="mt-4 border border-gray-300 rounded-md p-4 bg-gray-50 text-sm text-gray-800 whitespace-pre-line flex-1 overflow-y-auto"
        >
          {{ detail.details }}
        </div>
      </template>

      <!-- If module not found -->
      <template v-else>
        <h1 class="text-xl font-bold text-gray-900">Not Found</h1>
        <p class="mt-2 text-sm text-gray-700">
          This module does not exist in your infocards data.
        </p>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from "vue"
import { useRoute, useRouter } from "vue-router"
import rawModules from "../data/infocards_modules.json"

const router = useRouter()
const route = useRoute()

// Convert JSON object to array with ID field
const modules = Object.entries(rawModules).map(([id, v]) => ({ id, ...v }))

// Get module ID from URL
const moduleId = computed(() => String(route.params.id || ""))

// Find detail for the module
const detail = computed(() => modules.find((m) => m.id === moduleId.value))

// On mount, set page title
onMounted(() => {
  if (detail.value) {
    document.title = `AI Test Platform - ${detail.value.title}`
  }
})

// Go back to info page
function goBack() {
  router.push("/info")
}
</script>
