<template>
  <div class="h-screen flex flex-col overflow-hidden">
    <!-- Navbar with toggle button -->
    <Navbar @toggle-sidebar="isSidebarOpen = !isSidebarOpen" />

    <div class="flex flex-1 overflow-hidden">
      <!-- Sidebar -->
      <Sidebar
        :is-open="isSidebarOpen"
        @close="isSidebarOpen = false"
        class="flex-shrink-0"
      />

      <!-- Toggle button -->
      <div class="relative w-10">
        <button
          @click="isSidebarOpen = !isSidebarOpen"
          class="absolute right-0 top-1/3 -translate-y-1/2 
           z-10 inline-flex items-center justify-center 
           w-12 h-12 bg-white border border-gray-300 
           rounded-lg shadow-sm hover:bg-gray-50 hover:shadow-md
           focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2
           transition-all duration-200"
          :aria-label="isSidebarOpen ? 'Close sidebar' : 'Open sidebar'"
        >
          <svg 
            class="w-3 h-3 text-gray-600 transition-transform duration-200" 
            :class="{ 'rotate-180': !isSidebarOpen }"
            fill="none" 
            viewBox="0 0 24 24" 
            stroke="currentColor"
          >
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
          </svg>
        </button>
      </div>

      <!-- Main content area -->
      <main class="flex-1 p-4 md:p-6 lg:p-8 flex flex-col overflow-hidden">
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
