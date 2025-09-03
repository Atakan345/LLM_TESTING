<template>
  <!-- Top navigation bar container -->
  <header class="bg-white border-b border-gray-200">
    <!-- Responsive inner container with spacing -->
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
      <!-- Left: Brand and mobile menu button -->
      <div class="flex items-center gap-3">
        <!-- Mobile hamburger button. Visible on small screens only (md:hidden). -->
        <!-- Clicking emits 'toggle-sidebar' so the parent App can open/close the Sidebar. -->
        <button
          type="button"
          class="md:hidden inline-flex items-center justify-center p-2 rounded-md text-gray-600 hover:text-gray-900 hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-primary"
          aria-label="Open sidebar"
          @click="$emit('toggle-sidebar')"
        >
          <!-- Simple icon (three bars) -->
          <svg class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>

        <!-- Brand/logo area. You can swap this text for a logo image later. -->
        <router-link to="/tests" class="text-lg font-semibold text-gray-900 hover:text-primary">
          AI Test Platform
        </router-link>
      </div>

      <!-- Right: Navigation links. Hidden on very small screens if desired; here we keep them visible. -->
      <nav class="flex items-center gap-6">
        <!-- Each router-link uses a scoped slot to access isActive, so we can style the active page. -->
        <router-link to="/info" v-slot="{ isActive }">
          <span
            class="text-sm font-medium transition-colors"
            :class="isActive ? 'text-primary' : 'text-gray-600 hover:text-gray-900'"
          >
            Info
          </span>
        </router-link>

        <router-link to="/results" v-slot="{ isActive }">
          <span
            class="text-sm font-medium transition-colors"
            :class="isActive ? 'text-primary' : 'text-gray-600 hover:text-gray-900'"
          >
            Results
          </span>
        </router-link>

        <router-link to="/tests" v-slot="{ isActive }">
          <span
            class="text-sm font-medium transition-colors"
            :class="isActive ? 'text-primary' : 'text-gray-600 hover:text-gray-900'"
          >
            Tests
          </span>
        </router-link>
      </nav>
    </div>
  </header>
</template>

<script setup>
// This component emits a custom event 'toggle-sidebar' when the hamburger is clicked.
// The parent (App.vue) listens to this event to open or close the Sidebar on mobile.
defineEmits(['toggle-sidebar'])
</script>