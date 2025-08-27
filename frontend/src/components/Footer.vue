<template>
  <!-- Simple footer across the bottom of the app -->
  <footer class="bg-white border-t border-gray-200">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col md:flex-row items-start md:items-center justify-between gap-3">
      <!-- Contact information. You can replace this with your org/team details. -->
      <div class="text-sm text-gray-600">
        Contact: <a href="mailto:team@example.com" class="text-primary hover:text-primary-dark">team@example.com</a>
      </div>
      <!-- GitHub link for source code or issue reporting. -->
      <div class="text-sm">
        <a
          href="https://github.com/Atakan345/LLM_TESTING"
          target="_blank"
          rel="noopener noreferrer"
          class="text-gray-600 hover:text-gray-900"
        >
          GitHub Repository
        </a>
      </div>
    </div>
  </footer>
</template>

<script setup>
// This footer is intentionally minimal. To customize later, you can:
// - Replace email and link with real contacts
// - Add social icons (e.g., Twitter, LinkedIn) with accessible labels
// - Include app version or build info if needed
</script>