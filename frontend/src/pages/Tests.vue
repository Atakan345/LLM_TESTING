<template>
  <div class="grid grid-cols-1 md:grid-cols-12 gap-6">
    <!-- Left: Models list (only on md+). On mobile, users manage models via the main Sidebar. -->
    <aside class="hidden md:block md:col-span-3">
      <div class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
        <h2 class="text-sm font-semibold text-gray-900">Available Models</h2>
        <ul class="mt-3 space-y-2" v-if="store.models.length">
          <li v-for="model in store.models" :key="model.id" class="flex items-center justify-between p-2 rounded-md border border-gray-200">
            <label class="flex items-center gap-2 cursor-pointer">
              <input
                type="radio"
                name="selectedModelTests"
                :value="model.id"
                :checked="store.selectedModelId === model.id"
                @change="store.selectModel(model.id)"
              />
              <div class="flex flex-col">
                <span class="text-sm text-gray-900">{{ model.name }}</span>
                <span class="text-xs text-gray-500">{{ model.description || 'No description' }}</span>
              </div>
            </label>
          </li>
        </ul>
        <p v-else class="text-xs text-gray-500 mt-2">No models yet. Use the left Sidebar to add one.</p>
      </div>
    </aside>

    <!-- Right: Test modules selection and runner -->
    <section class="md:col-span-9 space-y-6">
      <div class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
        <h1 class="text-xl font-bold text-gray-900">Tests</h1>
        <p class="text-sm text-gray-600 mt-1">Select which modules to run. If none are selected, all 16 will run.</p>

        <!-- Grid of test modules with checkbox and short description -->
        <div class="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div
            v-for="module in modules"
            :key="module.key"
            class="border border-gray-200 rounded-md p-3"
          >
            <label class="flex items-start gap-2">
              <!-- Checkbox toggles a key in the Set. @change updates selection state. -->
              <input type="checkbox" :checked="selected.has(module.key)" @change="toggle(module.key)" />
              <div>
                <div class="text-sm font-medium text-gray-900">{{ module.name }}</div>
                <div class="text-xs text-gray-600">{{ module.description }}</div>
              </div>
            </label>

            <!-- Expandable section that shows sample prompts for this test module -->
            <Expandable class="mt-2" :title="'Sample prompts'">
              <ul class="list-disc list-inside text-xs text-gray-700 space-y-1">
                <li v-for="(p, idx) in module.samplePrompts" :key="idx">{{ p }}</li>
              </ul>
            </Expandable>
          </div>
        </div>
      </div>

      <!-- Runner section with progress and Run All Tests button -->
      <div class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
        <div class="flex items-center justify-between">
          <h2 class="text-lg font-semibold text-gray-900">Runner</h2>
          <!-- Show live percentage next to the bar for clarity -->
          <span class="text-sm text-gray-600" v-if="store.isRunning">{{ store.testProgress }}%</span>
        </div>

        <!-- Progress bar reflects store.testProgress. Shown only while running. -->
        <div class="mt-3" v-if="store.isRunning">
          <ProgressBar :value="store.testProgress" />
        </div>

        <!-- Primary action button starts the test run. Disabled while in progress. -->
        <button
          type="button"
          class="mt-4 inline-flex items-center justify-center rounded-md bg-primary text-white text-sm font-medium px-4 py-2 hover:bg-primary-dark disabled:opacity-60 disabled:cursor-not-allowed"
          :disabled="store.isRunning"
          @click="handleRun"
        >
          Run All Tests
        </button>
        <!-- Button behavior: On click, we call the store.runAllTests with the selected module keys.
             When the promise resolves, we navigate to the Results page to show outcomes. -->
      </div>
    </section>
  </div>
</template>

<script setup>
// Tests page lets users choose modules and start a simulated run. The run updates progress in the store
// and finally redirects to the Results page.
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAppStore, TEST_MODULES } from '../stores/app'
import Expandable from '../components/Expandable.vue'
import ProgressBar from '../components/ProgressBar.vue'

const store = useAppStore()
const router = useRouter()

// Selected module keys are tracked with a Set for fast add/remove
const selected = ref(new Set())

// Expose the static modules array for rendering
const modules = TEST_MODULES

// Toggle selection handler for a checkbox
function toggle(key) {
  const next = new Set(selected.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  selected.value = next
}

// Handle the Run All Tests button click
async function handleRun() {
  const keys = Array.from(selected.value)
  const result = await store.runAllTests(keys)
  if (result?.success) {
    // After successful completion, redirect to the Results page to inspect outcomes
    router.push('/results')
  }
}

// Ensure store initial state is loaded from localStorage when we first land here
onMounted(() => {
  store.loadFromLocalStorage()
})
</script>