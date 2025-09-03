<template>
  <aside 
    v-if="isOpen" 
    class="md:flex md:flex-col md:w-80 md:border-r md:border-gray-200 md:bg-white p-4"
  >
    <section>
      <h2 class="text-sm font-semibold text-gray-900">Model</h2>

      <!-- Form for entering model details -->
      <form class="mt-3 space-y-3" @submit.prevent="onSubmit">
        <!-- Model Name -->
        <label class="block">
          <span class="text-xs text-gray-700">Model Name</span>
          <input
            v-model="form.name"
            :disabled="!!store.model?.name"
            required
            placeholder="ExampleGPT"
            class="mt-1 w-full rounded-md border px-3 py-2 text-sm disabled:bg-gray-100" 
          />
        </label>

        <!-- API Key -->
        <label class="block">
          <span class="text-xs text-gray-700">API Key</span>
          <input 
            type="password" 
            v-model="form.apiKey" 
            :disabled="!!store.model?.apiKey"
            required 
            placeholder="sk-..."
            class="mt-1 w-full rounded-md border px-3 py-2 text-sm disabled:bg-gray-100" 
          />
        </label>

        <!-- Model URL -->
        <label class="block">
          <span class="text-xs text-gray-700">Model URL</span>
          <input 
            type="text" 
            v-model="form.url" 
            :disabled="!!store.model?.url" 
            placeholder="http://..."
            class="mt-1 w-full rounded-md border px-3 py-2 text-sm disabled:bg-gray-100" 
          />
        </label>

        <!-- Save button -->
        <button 
          type="submit"
          class="w-full bg-primary text-white px-3 py-2 rounded-md text-sm hover:bg-primary-dark disabled:opacity-60"
          :disabled="!!store.model?.name" 
        >
          Save
        </button>
      </form>
    </section>

    <!-- Display saved model info after saving -->
    <section v-if="store.model" class="mt-6 p-3 border rounded-md bg-gray-50">
      <h3 class="text-sm font-semibold text-gray-800">Saved Model</h3>
      <p class="text-xs text-gray-700 mt-1"><strong>Name:</strong> {{ store.model.name }}</p>
      <p class="text-xs text-gray-700"><strong>URL:</strong> {{ store.model.url || '—' }}</p>
    </section>
  </aside>
</template>

<script setup>
import { reactive } from 'vue'
import { useAppStore } from '../stores/app'

const props = defineProps({ isOpen: { type: Boolean, default: true } })
defineEmits(['close'])

const store = useAppStore()

// Local form state
const form = reactive({ name: '', apiKey: '', url: '' })

function onSubmit() {
  console.log("📌 Save button clicked")
  console.log("Form values:", form)

  if (!form.name || !form.apiKey) {
    console.warn("⚠️ Missing required fields")
    return
  }

  console.log("➡️ Calling store.saveModel with:", { ...form })
  store.saveModel({ ...form })

  console.log("✅ Store after saving:", store.model)
}
</script>
