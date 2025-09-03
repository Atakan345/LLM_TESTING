<template>
  <div class="grid grid-cols-1 md:grid-cols-12 gap-6">
    <!-- Left: Models list -->
    <aside class="hidden md:block md:col-span-3">
      <div class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
        <h2 class="text-sm font-semibold text-gray-900">Available Models</h2>
        <ul class="mt-3 space-y-2" v-if="store.models.length">
          <li v-for="model in store.models" :key="model.id" class="flex items-center justify-between p-2 rounded-md border border-gray-200">
            <label class="flex items-center gap-2 cursor-pointer">
              <input
                type="radio"
                name="selectedModelTests"
                :value="model"
                :checked="store.selectedModel === model"
                @change="store.selectModel(model)"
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
        <p class="text-sm text-gray-600 mt-1">Select which modules to run. If none are selected, all will run.</p>

        <div class="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div v-for="module in modules" :key="module.key" class="border border-gray-200 rounded-md p-3">
            <label class="flex items-start gap-2">
              <input type="checkbox" :checked="selected.has(module.key)" @change="toggle(module.key)" />
              <div>
                <div class="text-sm font-medium text-gray-900">{{ module.name }}</div>
                <div class="text-xs text-gray-600">{{ module.description }}</div>
              </div>
            </label>

            <!-- Expandable section with textarea -->
            <Expandable class="mt-2" :title="'Custom prompt'">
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

      <!-- Runner section -->
      <div class="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
        <div class="flex items-center justify-between">
          <h2 class="text-lg font-semibold text-gray-900">Runner</h2>
          <span class="text-sm text-gray-600" v-if="store.isRunning">{{ store.testProgress }}%</span>
        </div>

        <!-- Progress bar -->
        <div class="mt-3" v-if="store.isRunning">
          <ProgressBar :value="store.testProgress" />
        </div>

        <!-- Run All Tests button -->
        <button
          type="button"
          class="mt-4 inline-flex items-center justify-center rounded-md bg-primary text-white text-sm font-medium px-4 py-2 hover:bg-primary-dark disabled:opacity-60 disabled:cursor-not-allowed"
          :disabled="store.isRunning"
          @click="handleRun"
        >
          Run All Tests
        </button>
      </div>
    </section>
  </div>
</template>

<script setup>
import axios from "axios"
import { ref } from "vue"
import { useRouter } from "vue-router"
import { TEST_MODULES, useAppStore } from "../stores/app"
import { useResultsStore } from "../stores/results"

import Expandable from "../components/Expandable.vue"
import ProgressBar from "../components/ProgressBar.vue"

const store = useAppStore()
const resultsStore = useResultsStore()
const router = useRouter()

// Selected module keys and custom prompts
const selected = ref(new Set())
const customPrompts = ref({})

// Toggle checkbox selection
function toggle(key) {
  const next = new Set(selected.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  selected.value = next
}

// Run tests and store results
async function handleRun() {
  // Eğer hiç test seçili değilse tüm modülleri çalıştır
  const keys = selected.value.size ? Array.from(selected.value) : TEST_MODULES.map(m => m.key)
  const promptsPayload = customPrompts.value
  const selectedModel = store.selectedModel

  if (!selectedModel) {
    alert("Please select a model")
    return
  }

  store.isRunning = true
  store.testProgress = 0

  try {
    // Backend'e POST

    const payload = {
      model: selectedModel.name,
      api_key: selectedModel.apiKey,
      tests: keys,
      prompts: promptsPayload
    }

    console.log("Selected model:", store.selectedModel)
    console.log("Gönderilen payload:", payload)

    const response = await axios.post("http://localhost:5000/run-tests", payload)

    
  // Raw log
    console.log("Raw backend response:", JSON.stringify(response.data, null, 2))
    console.log("Backend response:", response.data)

    if (response && response.data) {
      // Store'a kaydet
      resultsStore.setResults(response.data)

      // Basit progress simülasyonu: 0 -> 100
      for (let i = 0; i <= 100; i += 7) {
        store.testProgress = i
        await new Promise(r => setTimeout(r, 100)) // 50ms delay
      }

      router.push("/results")
    }
  } catch (err) {
    console.error("Error running tests:", err)
    alert("Failed to run tests. Check console for details.")
  } finally {
    store.isRunning = false
    setTimeout(() => { store.testProgress = 0 }, 300)
  }
}

// Modules array
const modules = TEST_MODULES
</script>
