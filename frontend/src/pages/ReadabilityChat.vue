<template>
  <div class="h-screen overflow-hidden p-6 bg-gray-50 flex gap-6">
    <!-- Chat column -->
    <div class="flex-1 min-h-0 bg-white border border-gray-200 rounded-lg shadow-sm flex flex-col overflow-hidden h-full max-h-full">
      <div class="px-4 py-3 border-b flex items-center justify-between shrink-0">
        <div class="text-lg font-semibold">Readability Chat</div>
        <div class="flex items-center gap-2">
          <span v-if="store.ended" class="px-2 py-1 text-xs rounded-full bg-gray-200 text-gray-700">Session Ended</span>
          <button v-else @click="onEnd" class="px-3 py-1.5 text-sm rounded-md bg-red-600 text-white hover:bg-red-700">End Session</button>
        </div>
      </div>
      <div v-if="store.error" class="mx-4 my-3 p-3 text-sm rounded-md bg-red-50 text-red-700 border border-red-200">
        {{ store.error }}
      </div>
      <div class="flex-1 min-h-0 overflow-y-auto p-4 space-y-4 custom-scroll">
        <div v-for="m in store.messages" :key="m._id" class="flex">
          <div :class="m.role === 'user' ? 'ml-auto bg-blue-50' : 'mr-auto bg-gray-100'" class="max-w-[70%] px-4 py-2 rounded-lg whitespace-pre-wrap">
            <div class="text-xs text-gray-500 mb-1 capitalize">{{ m.role }}</div>
            <div class="text-gray-900">{{ m.content }}</div>
          </div>
        </div>
      </div>
      <div class="p-3 border-t flex gap-2 shrink-0">
        <input
          v-model="draft"
          type="text"
          placeholder="Write a prompt..."
          class="flex-1 border rounded-md px-3 py-2 text-sm disabled:bg-gray-100"
          :disabled="store.isSending"
          @keydown.enter.prevent="onSend"
        />
        <button :disabled="!canSend" @click="onSend" class="px-4 py-2 bg-primary text-white rounded-md disabled:opacity-60">Send</button>
      </div>
    </div>

    <!-- Analysis column -->
    <div class="w-96 bg-white border border-gray-200 rounded-lg shadow-sm p-4">
      <h3 class="text-lg font-semibold mb-3">Analysis</h3>
      <div v-if="lastAssistant">
        <p class="text-sm"><span class="font-medium">Score:</span> {{ lastAssistant.readability?.score ?? 'N/A' }}</p>
        <p class="text-sm"><span class="font-medium">Level:</span> {{ lastAssistant.readability?.level ?? 'N/A' }}</p>
        <p class="text-sm"><span class="font-medium">Words:</span> {{ lastAssistant.readability?.words ?? 'N/A' }}</p>
        <p class="text-sm"><span class="font-medium">Sentences:</span> {{ lastAssistant.readability?.sentences ?? 'N/A' }}</p>
        <p class="text-sm"><span class="font-medium">Syllables:</span> {{ lastAssistant.readability?.syllables ?? 'N/A' }}</p>
        <p class="text-sm"><span class="font-medium">Avg syllables/word:</span> {{ lastAssistant.readability?.avg_syllables_per_word ?? 'N/A' }}</p>
        <p class="text-sm text-gray-600 mt-2">The metrics are calculated automatically for each assistant message.</p>
      </div>
      <div v-else class="text-sm text-gray-500">There is no assistant response yet.</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useAppStore } from '../stores/app'
import { useReadabilityChatStore } from '../stores/readabilityChat'

const route = useRoute()
const app = useAppStore()
const store = useReadabilityChatStore()

const draft = ref('')

const lastAssistant = computed(() => [...store.messages].reverse().find(m => m.role === 'assistant'))
const canSend = computed(() => !!draft.value.trim() && !!app.model?.apiKey && !store.isSending && !store.ended)

async function ensureSession() {
  const sid = route.params.id
  if (!store.sessionId && sid) {
    store.sessionId = sid
    await store.loadMessages()
  }
}

async function onSend() {
  const text = draft.value.trim()
  if (!text) return
  if (store.ended) return
  if (!app.model?.name || !app.model?.apiKey || !app.model?.url) {
    alert('Please save a model first!')
    return
  }
  try {
    await store.sendMessage({
      content: text,
      model: { name: app.model.name, url: app.model.url },
      apiKey: app.model.apiKey,
      temperature: app.generation?.temperature,
      maxTokens: app.generation?.maxTokens,
    })
    draft.value = ''
  } catch (err) {
    const message = err?.response?.data?.error || err?.message || 'Failed to send message'
    alert(message)
  }
}

onMounted(() => {
  ensureSession()
})

async function onEnd() {
  try {
    await store.endSession()
  } catch (e) {
    // error already captured in store
  }
}
</script>

<style scoped>
.bg-primary { background-color: #2563eb; }
.custom-scroll {
  scrollbar-width: thin;
  scrollbar-color: rgba(100, 116, 139, 0.6) transparent;
}
.custom-scroll::-webkit-scrollbar {
  width: 8px;
}
.custom-scroll::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scroll::-webkit-scrollbar-thumb {
  background-color: rgba(100, 116, 139, 0.6);
  border-radius: 9999px;
}
</style>
