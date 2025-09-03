<template>
  <aside v-if="isOpen" class="md:flex md:flex-col md:w-80 md:border-r md:border-gray-200 md:bg-white p-4">
    <section>
      <h2 class="text-sm font-semibold text-gray-900">Model</h2>

      <!-- submit.prevent prevents page reload -->
      <form class="mt-3 space-y-3" @submit.prevent="saveModel">
        <label class="block">
          <span class="text-xs text-gray-700">Model Name</span>
          <input v-model="form.name" required placeholder="ExampleGPT"
            class="mt-1 w-full rounded-md border px-3 py-2 text-sm" />
        </label>

        <label class="block">
          <span class="text-xs text-gray-700">API Key</span>
          <input type="password" v-model="form.apiKey" required placeholder="sk-..."
            class="mt-1 w-full rounded-md border px-3 py-2 text-sm" />
        </label>

        <label class="block">
          <span class="text-xs text-gray-700">Model URL</span>
          <input type="text" v-model="form.url" placeholder="http://..."
            class="mt-1 w-full rounded-md border px-3 py-2 text-sm" />
        </label>

        <button type="submit"
          class="w-full bg-primary text-white px-3 py-2 rounded-md text-sm hover:bg-primary-dark">
          Save
        </button>
      </form>
    </section>
  </aside>
</template>

<script setup>
import { reactive } from 'vue'
import { useAppStore } from '../stores/app'

const props = defineProps({ isOpen: { type: Boolean, default: true } })
defineEmits(['close'])

const store = useAppStore()
const form = reactive({ name: '', apiKey: '', url: '' })

// Save model to Pinia store
function saveModel() {
  if (!form.name || !form.apiKey) return      // prevent saving empty model
  store.setModel({ ...form })                 // update store
  form.name = ''
  form.apiKey = ''
  form.url = ''
}
</script>
