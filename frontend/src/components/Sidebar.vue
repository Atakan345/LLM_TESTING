<template>
  <!-- Desktop persistent sidebar: visible on md+ screens -->
  <aside class="hidden md:flex md:flex-col md:w-80 md:border-r md:border-gray-200 md:bg-white md:overflow-y-auto">
    <!-- Sidebar content wrapper with padding for spacing -->
    <div class="p-4 space-y-6">
      <!-- Section: Add a new model -->
      <section>
        <h2 class="text-sm font-semibold text-gray-900">Add Model</h2>
        <p class="text-xs text-gray-500 mt-1">Provide a name, API key, and optional description. Click Save to add.</p>

        <!-- Model form. Using @submit.prevent to avoid page reload and call add handler. -->
        <form class="mt-3 space-y-3" @submit.prevent="handleAddModel">
          <!-- Model name input. v-model binds input value to local reactive state. -->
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

          <!-- API key input. In a real app, keep it secret; here stored locally for demonstration. -->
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

          <!-- Optional description, useful for notes (e.g., org, endpoint). -->
          <label class="block">
            <span class="text-xs text-gray-700">Description</span>
            <textarea
              v-model="form.description"
              rows="2"
              placeholder="Short notes about this model"
              class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent"
            />
          </label>

          <!-- Save button submits the form. @click is not needed because we handle @submit on the <form>. -->
          <button
            type="submit"
            class="w-full inline-flex items-center justify-center rounded-md bg-primary text-white text-sm font-medium px-3 py-2 hover:bg-primary-dark transition-colors"
          >
            Save Model
          </button>
        </form>
      </section>

      <!-- Section: Manage existing models -->
      <section>
        <h2 class="text-sm font-semibold text-gray-900">Models</h2>
        <p class="text-xs text-gray-500 mt-1">Select a model to use for tests. Remove models you no longer need.</p>

        <!-- List of models from the store. Radio buttons select the active model. -->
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

            <!-- Delete button removes the model from the store. -->
            <button
              type="button"
              class="text-xs text-red-600 hover:text-red-800"
              @click="store.deleteModel(model.id)"
            >
              Delete
            </button>
          </li>
        </ul>
        <p class="mt-3 text-xs text-gray-500" v-else>No models yet. Add one above.</p>
      </section>
    </div>
  </aside>

  <!-- Mobile slide-over sidebar: shown when isOpen is true (prop controlled by parent). -->
  <transition name="fade">
    <div v-if="isOpen" class="md:hidden fixed inset-0 z-40">
      <!-- Click on the semi-transparent overlay to close the sidebar. -->
      <div class="absolute inset-0 bg-black/30" @click="$emit('close')"></div>

      <div class="absolute inset-y-0 left-0 w-80 bg-white border-r border-gray-200 shadow-xl p-4 overflow-y-auto">
        <!-- Close button in the top-right of the panel -->
        <div class="flex justify-end">
          <button
            type="button"
            class="p-2 rounded-md text-gray-600 hover:text-gray-900 hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-primary"
            aria-label="Close sidebar"
            @click="$emit('close')"
          >
            <svg class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <!-- Reuse the same content as desktop -->
        <div class="space-y-6">
          <section>
            <h2 class="text-sm font-semibold text-gray-900">Add Model</h2>
            <p class="text-xs text-gray-500 mt-1">Provide details and save to add.</p>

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
                />
              </label>

              <button
                type="submit"
                class="w-full inline-flex items-center justify-center rounded-md bg-primary text-white text-sm font-medium px-3 py-2 hover:bg-primary-dark transition-colors"
              >
                Save Model
              </button>
            </form>
          </section>

          <section>
            <h2 class="text-sm font-semibold text-gray-900">Models</h2>
            <ul class="mt-3 space-y-2" v-if="store.models.length">
              <li v-for="model in store.models" :key="model.id" class="flex items-center justify-between gap-2 p-2 rounded-md border border-gray-200">
                <label class="flex items-center gap-2 cursor-pointer">
                  <input
                    type="radio"
                    name="selectedModelMobile"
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
            <p class="mt-3 text-xs text-gray-500" v-else>No models yet. Add one above.</p>
          </section>
        </div>
      </div>
    </div>
  </transition>
</template>

<script setup>
// Props control whether the mobile sidebar is open.
// The parent can react to the 'close' event to hide it.
import { reactive } from 'vue'
import { useAppStore } from '../stores/app'

const props = defineProps({
  isOpen: { type: Boolean, default: false },
})

defineEmits(['close'])

// Access the central Pinia store to read/write models
const store = useAppStore()

// Local reactive state for the add-model form
const form = reactive({ name: '', apiKey: '', description: '' })

// Called when the user submits the form. Adds the model to the store and clears inputs.
function handleAddModel() {
  if (!form.name || !form.apiKey) return
  store.addModel({ name: form.name, apiKey: form.apiKey, description: form.description })
  form.name = ''
  form.apiKey = ''
  form.description = ''
}
</script>

<style scoped>
/* Simple transition for the mobile overlay */
.fade-enter-active, .fade-leave-active { transition: opacity 0.15s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>