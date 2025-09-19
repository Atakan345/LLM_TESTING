<template>
  <!-- Main page container with scrollable content -->
  <div class="h-full bg-gray-50 overflow-y-auto">
    <div class="min-h-full p-6">
      <div class="max-w-4xl mx-auto">
        
        <!-- Page header -->
        <div class="text-center mb-8">
          <h1 class="text-3xl font-bold text-gray-900">About the AI Test Platform</h1>
          <p class="mt-4 text-lg text-gray-600 max-w-2xl mx-auto">
            This platform provides a suite of evaluation modules. Click on a module to see details.
          </p>
        </div>

        <!-- Modules grid -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6 pb-8">
          <div
            v-for="module in modules"
            :key="module.id"
            class="p-6 bg-white border border-gray-200 rounded-lg shadow-sm cursor-pointer hover:shadow-md hover:border-gray-300 transition-all duration-200"
            @click="goToDetail(module.id)"
          >
            <!-- Module title and description -->
            <h3 class="font-semibold text-gray-900 text-lg">{{ module.title }}</h3>
            <p class="text-sm text-gray-600 mt-2">{{ module.description }}</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Import router and JSON data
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
