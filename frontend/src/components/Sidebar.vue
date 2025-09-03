<template>
  <aside
    v-if="isOpen"
    class="md:flex md:flex-col md:w-80 md:border-r md:border-gray-200 md:bg-white md:overflow-y-auto p-4"
  >
    <!-- Add Model Section -->
    <section class="mb-6">
      <h2 class="text-sm font-semibold text-gray-900">Add Model</h2>
      <p class="text-xs text-gray-500 mt-1">Provide a name, API key, and optional description. Click Save to add.</p>

      <form class="mt-3 space-y-3" @submit.prevent="handleAddModel">
        <label class="block">
          <span class="text-xs text-gray-700">Model Name</span>
          <input
            type="text"
            v-model="form.name"
            required
            placeholder="e.g., ExampleGPT"
            class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent"
          />
        </label>

        <label class="block">
          <span class="text-xs text-gray-700">API Key</span>
          <input
            type="password"
            v-model="form.apiKey"
            required
            placeholder="sk-..."
            class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent"
          />
        </label>

        <label class="block">
          <span class="text-xs text-gray-700">Description</span>
          <textarea
            v-model="form.description"
            rows="2"
            placeholder="Short notes about this model"
            class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent"
          ></textarea>
        </label>

        <button
          type="submit"
          class="w-full inline-flex items-center justify-center rounded-md bg-primary text-white text-sm font-medium px-3 py-2 hover:bg-primary-dark transition-colors"
        >
          Save Model
        </button>
      </form>
    </section>

    <!-- Models List Section -->
    <section>
      <h2 class="text-sm font-semibold text-gray-900">Models</h2>
      <p class="text-xs text-gray-500 mt-1">Select a model to use for tests. Remove models you no longer need.</p>

      <ul class="mt-3 space-y-2" v-if="store.models.length">
        <li
          v-for="model in store.models"
          :key="model.id"
          class="flex items-center justify-between gap-2 p-2 rounded-md border border-gray-200"
        >
          <label class="flex items-center gap-2 cursor-pointer">
            <input
              type="radio"
              name="selectedModel"
              :value="model.id"
              :checked="store.selectedModelId === model.id"
              @change="store.selectModel(model.id)"
            />
            <div class="flex flex-col">
              <span class="text-sm text-gray-900">{{ model.name }}</span>
              <span class="text-xs text-gray-500">{{ model.description || 'No description' }}</span>
            </div>
          </label>
          <button type="button" class="text-xs text-red-600 hover:text-red-800" @click="store.deleteModel(model.id)">Delete</button>
        </li>
      </ul>

      <p v-else class="mt-3 text-xs text-gray-500">No models yet. Add one above.</p>
    </section>
  </aside>
</template>

<script setup>
import { reactive } from 'vue'
import { useAppStore } from '../stores/app'

const props = defineProps({
  isOpen: { type: Boolean, default: true }
})
defineEmits(['close'])

const store = useAppStore()
const form = reactive({ name: '', apiKey: '', description: '' })

function handleAddModel() {
  if (!form.name || !form.apiKey) return
  store.addModel({ name: form.name, apiKey: form.apiKey, description: form.description })
  form.name = ''
  form.apiKey = ''
  form.description = ''
}
</script>
