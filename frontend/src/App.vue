<template>
  <div class="h-screen flex flex-col overflow-hidden">
    <!-- Navbar with toggle button -->
    <Navbar @toggle-sidebar="isSidebarOpen = !isSidebarOpen" />

    <div class="flex flex-1 overflow-hidden">
      <!-- Sidebar -->
      <Sidebar
        v-if="!noSidebarPages.includes(route.name)"
        :is-open="isSidebarOpen"
        @close="isSidebarOpen = false"
        class="flex-shrink-0"
      />

      <!-- Toggle button sadece sidebar varsa görünsün -->
      <div v-if="!noSidebarPages.includes(route.name)" class="relative w-10">
        <button
          @click="isSidebarOpen = !isSidebarOpen"
          class="absolute right-0 top-1/2 -translate-y-1/2 
                z-20 flex items-center justify-center 
                w-9 h-9 bg-white border border-gray-300 
                rounded-full shadow-md hover:bg-gray-50 hover:shadow-lg
                focus:outline-none focus:ring-2 focus:ring-primary focus:ring-offset-2
                transition-all duration-200"
          :aria-label="isSidebarOpen ? 'Close sidebar' : 'Open sidebar'"
        >
          <!-- Ok ikonu: Açık → sola bakıyor, Kapalı → sağa bakıyor -->
          <svg 
            class="w-5 h-5 text-gray-700 transition-transform duration-300" 
            :class="{ 'rotate-180': isSidebarOpen }"
            fill="none" 
            viewBox="0 0 24 24" 
            stroke="currentColor"
          >
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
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
import { useRoute } from 'vue-router'
import Navbar from './components/Navbar.vue'
import Sidebar from './components/Sidebar.vue'
import Footer from './components/Footer.vue'
import { useAppStore } from './stores/app'

const isSidebarOpen = ref(true) // default open for web
const route = useRoute()

// Sidebar'ın görünmemesi gereken sayfalar
const noSidebarPages = ['Info', 'Results', 'InfoDetail']

const store = useAppStore()
onMounted(() => {
  store.loadFromLocalStorage()
})
</script>
