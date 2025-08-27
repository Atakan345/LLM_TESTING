<template>
  <div class="max-w-3xl mx-auto bg-white border border-gray-200 rounded-lg p-6 shadow-sm">
    <!-- Page header -->
    <h1 class="text-2xl font-bold text-gray-900 text-center">About the AI Test Platform</h1>
    <p class="mt-4 text-sm text-gray-700">
      This platform provides a suite of evaluation modules. Click on a module to see details.
    </p>

    <!-- Modules grid -->
    <div class="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
      <div
        v-for="module in modules"
        :key="module.id"
        class="p-4 border rounded-md bg-gray-50 cursor-pointer hover:bg-gray-100"
        @click="goToDetail(module.id)"
      >
        <h3 class="font-semibold text-gray-900">{{ module.title }}</h3>
        <p class="text-xs text-gray-600 mt-1">{{ module.description }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
// Import router and JSON
import { useRouter } from 'vue-router'
import rawModules from '../data/infocards_modules.json'

// Create router instance
const router = useRouter()

// Normalize JSON: convert object to array with ID field
const modules = Object.entries(rawModules).map(([id, v]) => ({ id, ...v }))

// Navigate to detail page
const goToDetail = (id) => {
  router.push(`/info/${id}`)
}
</script>
