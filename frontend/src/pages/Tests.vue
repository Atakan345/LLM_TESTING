<template>
  <!-- Full height container -->
  <div class="flex-1 flex items-center justify-center overflow-hidden">
    <!-- Big card -->
    <div class="w-full max-w-5xl bg-white border border-gray-200 rounded-lg p-6 shadow-sm flex flex-col gap-6 h-full">
      
      <!-- Header with title + Run button -->
      <div class="flex items-center justify-between">
        <h1 class="text-xl font-bold text-gray-900">Tests</h1>
        <button
          type="button"
          class="inline-flex items-center justify-center rounded-md bg-primary text-white text-sm font-medium px-4 py-2 hover:bg-primary-dark disabled:opacity-60 disabled:cursor-not-allowed"
          :disabled="store.isRunning"
          @click="handleRun"
        >
          Run Tests
        </button>
      </div>

      <!-- Info text -->
      <p class="text-sm text-gray-600">
        Select which modules to run. If none are selected, all will run.
      </p>

      <!-- Test modules -->
      <div class="flex-1 overflow-hidden flex flex-col">
        <div class="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4 overflow-y-auto pr-2">
          <div
            v-for="module in modules"
            :key="module.key"
            class="border border-gray-200 rounded-md p-3 relative"
          >
            <!-- Info icon positioned at top-right of card -->
            <div class="absolute top-3 right-3 group">
              <div class="w-5 h-5 bg-gray-100 hover:bg-gray-200 text-gray-500 hover:text-gray-700 cursor-help flex items-center justify-center rounded-full border border-gray-300 text-xs font-bold">
                i
              </div>
              <!-- Colorful improved tooltip - extra wide to prevent text cutoff -->
              <div class="absolute right-0 top-7 hidden group-hover:block bg-gradient-to-br from-blue-600 via-purple-600 to-indigo-700 text-white text-xs rounded-md px-4 py-3 shadow-xl z-20 w-96 leading-relaxed border border-blue-300/20 whitespace-nowrap overflow-visible">
                {{ module.description }}
                <!-- Tooltip arrow -->
                <div class="absolute -top-1 right-3 w-2 h-2 bg-blue-600 transform rotate-45"></div>
              </div>
            </div>

            <label class="flex items-start gap-2 pr-8">
              <input
                type="checkbox"
                :checked="selected.has(module.key)"
                @change="toggle(module.key)"
              />
              <div class="flex-1">
                <div class="text-sm font-medium text-gray-900">{{ module.name }}</div>
              </div>
            </label>

            <!-- Expandable prompt -->
            <Expandable class="mt-2" title="Prompt">
              <ul class="list-disc list-inside text-xs text-gray-700 space-y-1">
                <li v-for="(p, idx) in module.samplePrompts" :key="idx">{{ p }}</li>
              </ul>
              <textarea
                v-model="customPrompts[module.key]"
                placeholder="Enter custom prompt (optional)"
                class="w-full mt-2 p-2 text-sm border rounded-md"
              />
            </Expandable>
          </div>
        </div>
      </div>

      <!-- Runner compact -->
      <div v-if="store.isRunning" class="border-t pt-3">
        <div class="flex items-center gap-3">
          <ProgressBar :value="store.testProgress" class="flex-1" />
          <span class="text-sm text-gray-600 w-12 text-right">
            {{ store.testProgress }}%
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from "vue"
import { useRouter } from "vue-router"
//taking the tests from json file
import { TEST_MODULES } from "../stores/app"
import { useAppStore } from "../stores/app"
import { useResultsStore } from "../stores/results"

import ProgressBar from "../components/ProgressBar.vue"
import Expandable from "../components/Expandable.vue"

const modules = TEST_MODULES
const store = useAppStore()
const resultsStore = useResultsStore()
const router = useRouter()

// Selected test keys
const selected = ref(new Set())
// Optional custom prompts for each test
const customPrompts = ref({})

// Toggle checkbox selection
function toggle(key) {
  const next = new Set(selected.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  selected.value = next
}

// Run tests
async function handleRun() {
  // Make sure a model exists
  if (!store.model.name || !store.model.apiKey) {
    alert("Please add a model first!")
    return
  }

  store.isRunning = true
  store.testProgress = 0

  // If no tests selected, run all
  const keys = selected.value.size ? Array.from(selected.value) : TEST_MODULES.map(m => m.key)

  try {
    const data = await store.runAllTests(keys, customPrompts.value)
    resultsStore.setResults(data)
    
    // Wait for the progress bar animation to complete before navigating
    setTimeout(() => {
      router.push("/results")
    }, 400) // Small delay to show 100% completion
    
  } catch (err) {
    console.error("Error running tests:", err)
    alert("Failed to run tests. Check console.")
    store.isRunning = false
    store.testProgress = 0
  }
}
</script>
