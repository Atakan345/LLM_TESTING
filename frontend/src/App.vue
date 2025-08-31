<template>
  <div class="min-h-screen flex flex-col">
    <!-- Navbar with toggle button -->
    <Navbar @toggle-sidebar="isSidebarOpen = !isSidebarOpen" />

    <div class="flex flex-1 overflow-hidden">
      <!-- Sidebar -->
      <Sidebar
        :is-open="isSidebarOpen"
        @close="isSidebarOpen = false"
        class="flex-shrink-0"
      />

      <!-- Main content area -->
      <main class="flex-1 overflow-y-auto p-4 md:p-6 lg:p-8">
        <!-- Aesthetic toggle button with arrow icon -->
        <button
          @click="isSidebarOpen = !isSidebarOpen"
          class="mb-4 inline-flex items-center justify-center w-10 h-10 bg-white border border-gray-300 rounded-lg shadow-sm hover:bg-gray-50 hover:shadow-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 transition-all duration-200"
          :aria-label="isSidebarOpen ? 'Close sidebar' : 'Open sidebar'"
        >
          <!-- Arrow pointing left when open (to close), right when closed (to open) -->
          <svg 
            class="w-5 h-5 text-gray-600 transition-transform duration-200" 
            :class="{ 'rotate-180': !isSidebarOpen }"
            fill="none" 
            viewBox="0 0 24 24" 
            stroke="currentColor"
          >
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
          </svg>
        </button>

        <router-view />
      </main>
    </div>

    <Footer />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import Navbar from './components/Navbar.vue'
import Sidebar from './components/Sidebar.vue'
import Footer from './components/Footer.vue'
import { useAppStore } from './stores/app'

const isSidebarOpen = ref(true) // default open for web

const store = useAppStore()
onMounted(() => {
  store.loadFromLocalStorage()
})
</script>
