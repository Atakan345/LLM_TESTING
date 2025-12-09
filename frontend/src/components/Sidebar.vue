<template>
  <aside 
    v-if="isOpen" 
    class="md:flex md:flex-col md:w-72 md:border-r md:border-gray-200 md:bg-white p-4 shadow-lg rounded-r-lg"
  >
    <!-- Sidebar basligi -->
    <h2 class="text-sm font-semibold text-gray-900 mb-3">AI Model</h2>

    <!-- Form sadece Tests sayfasinda gösterilecek -->
    <section v-if="route.path === '/tests'">
      <form class="space-y-3" @submit.prevent="onSubmit">
        <!-- Provider Selection -->
        <label class="block">
          <span class="text-xs text-gray-600">Provider</span>
          <select
            v-if="!store.model?.name"
            v-model="modelForm.provider"
            class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:ring-1 focus:ring-primary focus:border-primary bg-white"
          >
            <option value="openrouter">OpenRouter</option>
            <option value="ollama">Local Ollama</option>
            <option value="custom">Custom (OpenAI Compatible)</option>
          </select>
          <div v-else class="mt-1 px-3 py-1 bg-gray-100 text-gray-800 rounded-full text-sm truncate">
            {{ store.model.provider === 'ollama' ? 'Local Ollama' : (store.model.provider === 'custom' ? 'Custom' : 'OpenRouter') }}
          </div>
        </label>

        <!-- Model Name -->
        <label class="block">
          <span class="text-xs text-gray-600">Model Name</span>
          <div v-if="store.model?.name" class="mt-1 px-3 py-1 bg-blue-50 text-blue-800 rounded-full text-sm truncate">
            {{ store.model.name.split('/')[0] }}
          </div>
          <input
            v-else
            v-model="modelForm.name"
            placeholder="ExampleGPT"
            required
            class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:ring-1 focus:ring-primary focus:border-primary"
          />
        </label>

        <!-- API Key -->
        <label v-if="modelForm.provider !== 'ollama'" class="block">
          <span class="text-xs text-gray-600">API Key</span>
          <div v-if="store.model?.apiKey" class="mt-1 px-3 py-1 bg-gray-100 text-gray-800 rounded-full text-sm">
            ********
          </div>
          <input 
            v-else
            type="password"
            v-model="modelForm.apiKey"
            :placeholder="modelForm.provider === 'openrouter' ? 'sk-...' : 'Optional (if needed)'"
            :required="modelForm.provider === 'openrouter'"
            class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:ring-1 focus:ring-primary focus:border-primary"
          />
        </label>

        <!-- Model URL -->
        <label v-if="modelForm.provider !== 'ollama'" class="block">
          <span class="text-xs text-gray-600">Model URL</span>
          <div v-if="store.model?.url" class="mt-1 px-3 py-1 bg-gray-100 text-gray-800 rounded-full text-sm truncate">
            {{ store.model.url }}
          </div>
          <input
            v-else
            v-model="modelForm.url"
            :placeholder="modelForm.provider === 'custom' ? 'http://localhost:8000/v1/chat/completions' : 'http://...'"
            :required="modelForm.provider === 'custom'"
            class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:ring-1 focus:ring-primary focus:border-primary"
          />
        </label>

        <button 
          v-if="!store.model?.name"
          type="submit"
          class="w-full bg-gradient-to-r from-blue-500 to-indigo-500 text-white text-sm font-medium py-1.5 rounded-lg shadow-md hover:from-blue-600 hover:to-indigo-600 transition-all duration-200"
        >
          Save Model
        </button>

      </form>

      <form class="space-y-3 mt-6" @submit.prevent="onSaveGeneration">
        <h3 class="text-xs font-semibold text-gray-700 uppercase tracking-wide">Generation Settings</h3>

        <label class="block">
          <span class="text-xs text-gray-600">Temperature</span>
          <input
            type="number"
            step="0.01"
            min="0"
            max="2"
            v-model.number="generationForm.temperature"
            @invalid="e => e.target.setCustomValidity('Value must be less than or equal to 2')"
            @input="e => e.target.setCustomValidity('')"
            class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:ring-1 focus:ring-primary focus:border-primary"
          />
        </label>

        <label class="block">
          <span class="text-xs text-gray-600">Max Tokens</span>
          <input
            type="number"
            min="1"
            v-model.number="generationForm.maxTokens"
            class="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:ring-1 focus:ring-primary focus:border-primary"
          />
        </label>

        <button
          type="submit"
          class="w-full bg-gradient-to-r from-blue-500 to-indigo-500 text-white text-sm font-medium py-1.5 rounded-lg shadow-md hover:from-blue-600 hover:to-indigo-600 transition-all duration-200"
        >
          Save Generation
        </button>
        <div v-if="showGenerationSuccess" class="mt-2 text-xs text-green-600 text-center font-medium">
          Temperature and Max Tokens values have been saved.
        </div>
      </form>
    </section>

    <!-- Saved Model badge, Tests sayfasinda gösterilecek -->
    <section v-if="store.model && route.path === '/tests'" class="mt-6">
      <h3 class="text-xs font-semibold text-gray-700 mb-1">Saved Model</h3>
      <div class="inline-block bg-blue-100 text-blue-800 text-xs font-medium px-3 py-1 rounded-full truncate hover:bg-blue-200 transition-colors duration-200">
        {{ store.model.name.split('/')[0] }}
      </div>
    </section>
  </aside>
</template>

<script setup>
import { reactive, watch, ref } from 'vue'
import { useAppStore } from '../stores/app'
import { useRoute } from 'vue-router'

const props = defineProps({ isOpen: { type: Boolean, default: true } })
defineEmits(['close'])

const store = useAppStore()
const route = useRoute()

// Local reactive form for initial entry
const modelForm = reactive({ provider: 'openrouter', name: '', apiKey: '', url: '' })
const generationForm = reactive({ temperature: 0.2, maxTokens: 512 })
const showGenerationSuccess = ref(false)

// Watch provider changes to auto-configure
watch(
  () => modelForm.provider,
  (newVal) => {
    if (newVal === 'ollama') {
      modelForm.url = 'http://localhost:11434/v1/chat/completions'
      modelForm.apiKey = 'ollama'
    } else if (newVal === 'custom') {
      // Clear fields for custom entry
      modelForm.url = ''
      modelForm.apiKey = ''
    } else {
      // Reset if switching back to OpenRouter? 
      // Maybe not strictly necessary to clear, but good for UX.
      // But allow user to type.
      if (modelForm.url.includes('localhost:11434')) {
        modelForm.url = ''
      }
      if (modelForm.apiKey === 'ollama') {
        modelForm.apiKey = ''
      }
    }
  }
)

// Sync form with store.model when sidebar opens or model changes
watch(
  [() => store.model, () => route.path],
  () => {
    if (store.model) {
      // Infer provider from URL if present
      let prov = store.model.provider || 'openrouter'
      if (!store.model.provider) {
        if (store.model.url?.includes('localhost') && store.model.url?.includes('11434')) {
          prov = 'ollama'
        } else if (store.model.url && !store.model.url.includes('openrouter')) {
          prov = 'custom'
        }
      }
      modelForm.provider = prov
      
      modelForm.name = store.model.name || ''
      modelForm.apiKey = store.model.apiKey || ''
      modelForm.url = store.model.url || ''
    }
  },
  { immediate: true }
)

watch(
  () => store.generation,
  (gen) => {
    if (!gen) return
    generationForm.temperature = gen.temperature ?? 0.2
    generationForm.maxTokens = gen.maxTokens ?? 512
  },
  { immediate: true, deep: true }
)

function onSubmit() {
  if (!modelForm.name || !modelForm.apiKey) return
  store.saveModel({ ...modelForm })
}

function onSaveGeneration() {
  store.updateGeneration({ ...generationForm })
  showGenerationSuccess.value = true
  setTimeout(() => {
    showGenerationSuccess.value = false
  }, 3000)
}
</script>

<style scoped>
/* Küçük detaylar ile modern efektler */
.truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
