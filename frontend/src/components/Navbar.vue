<template>
  <!-- Top navigation bar container -->
  <header class="bg-white border-b border-gray-200">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
      <!-- Left: Brand and mobile menu button -->
      <div class="flex items-center gap-3">
        <!-- Mobile hamburger button -->
        <button
          type="button"
          class="md:hidden inline-flex items-center justify-center p-2 rounded-md text-gray-600 hover:text-gray-900 hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-primary"
          aria-label="Open sidebar"
          @click="$emit('toggle-sidebar')"
        >
          <svg class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>

        <!-- Brand/logo area -->
        <router-link to="/tests" class="text-lg font-semibold text-gray-900 hover:text-primary">
          AI Test Platform
        </router-link>
      </div>

      <!-- Right: Navigation links -->
      <nav class="flex items-center gap-4">
        <!-- Info -->
        <router-link to="/info" v-slot="{ isActive }">
          <span
            class="text-sm font-medium px-3 py-1 rounded-full transition-colors"
            :class="isActive 
              ? 'bg-primary text-white' 
              : 'bg-gray-100 text-gray-700 hover:bg-gray-200 hover:text-gray-900'"
          >
            Info
          </span>
        </router-link>

        <!-- Results -->
        <router-link to="/results" v-slot="{ isActive }">
          <span
            class="text-sm font-medium px-3 py-1 rounded-full transition-colors"
            :class="isActive 
              ? 'bg-primary text-white' 
              : 'bg-gray-100 text-gray-700 hover:bg-gray-200 hover:text-gray-900'"
          >
            Results
          </span>
        </router-link>

        <!-- Tests -->
        <router-link to="/tests" v-slot="{ isActive }">
          <span
            class="text-sm font-medium px-3 py-1 rounded-full transition-colors"
            :class="isActive 
              ? 'bg-primary text-white' 
              : 'bg-gray-100 text-gray-700 hover:bg-gray-200 hover:text-gray-900'"
          >
            Tests
          </span>
        </router-link>
      </nav>
    </div>
  </header>
</template>

<script setup>
defineEmits(['toggle-sidebar'])
</script>
