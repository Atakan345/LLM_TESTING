<template>
  <!-- App shell organizes the page into header (Navbar), sidebar, main content, and footer -->
  <div class="min-h-screen flex flex-col">
    <!-- Top navigation bar with links to Info, Results, Tests -->
    <!-- The Navbar emits a custom event when the hamburger button is clicked on small screens -->
    <Navbar
      @toggle-sidebar="isSidebarOpen = !isSidebarOpen"
    />

    <div class="flex flex-1 overflow-hidden">
      <!-- Sidebar on the left. On desktop it's fixed; on mobile it's a slide-over panel. -->
      <Sidebar
        :is-open="isSidebarOpen"
        @close="isSidebarOpen = false"
        class="flex-shrink-0"
      />

      <!-- Main content area where routed pages are displayed -->
      <main class="flex-1 overflow-y-auto p-4 md:p-6 lg:p-8">
        <!-- router-view renders the active page component based on the URL -->
        <router-view />
      </main>
    </div>

    <!-- Footer with contact info and GitHub link -->
    <Footer />
  </div>
</template>

<script setup>
// Composition API <script setup> block keeps this component concise and performant.
// We store whether the Sidebar is open in a local reactive variable.
import { ref, onMounted } from 'vue'
import Navbar from './components/Navbar.vue'
import Sidebar from './components/Sidebar.vue'
import Footer from './components/Footer.vue'
import { useAppStore } from './stores/app'

// Controls mobile sidebar visibility. Default closed on small screens.
const isSidebarOpen = ref(false)

// Load persisted store state (models, results) when the app starts
const store = useAppStore()
onMounted(() => {
  store.loadFromLocalStorage()
})
</script>