<template>
  <div class="h-screen overflow-hidden p-6 bg-gray-50 flex gap-6">
    <!-- Chat column -->
    <div class="flex-1 min-h-0 bg-white border border-gray-200 rounded-lg shadow-sm flex flex-col overflow-hidden h-full max-h-full">
      <div class="px-4 py-3 border-b flex items-center justify-between shrink-0">
        <div class="text-lg font-semibold">Edge Case Chat</div>
        <div class="flex items-center gap-2">
          <span v-if="store.ended" class="px-2 py-1 text-xs rounded-full bg-gray-200 text-gray-700">Session Ended</span>
          <button v-else @click="onEnd" class="px-3 py-1.5 text-sm rounded-md bg-red-600 text-white hover:bg-red-700">End Session</button>
        </div>
      </div>
      <div v-if="store.error" class="mx-4 my-3 p-3 text-sm rounded-md bg-red-50 text-red-700 border border-red-200">
        {{ store.error }}
      </div>
      <div ref="messageContainer" class="flex-1 min-h-0 overflow-y-auto p-4 space-y-4 custom-scroll">
        <div v-for="m in store.messages" :key="m._id" class="flex">
          <div :class="m.role === 'user' ? 'ml-auto bg-blue-50' : 'mr-auto bg-gray-100'" class="max-w-[70%] px-4 py-2 rounded-lg whitespace-pre-wrap">
            <div class="text-xs text-gray-500 mb-1 capitalize">{{ m.role }}</div>
            <div class="text-gray-900">{{ m.content }}</div>
          </div>
        </div>
        <div v-if="store.assistantTyping" class="flex">
          <div class="mr-auto bg-gray-100 max-w-[70%] px-4 py-2 rounded-lg text-sm text-gray-700 flex items-center gap-3">
            <div class="flex items-center gap-1">
              <span
                v-for="n in 3"
                :key="n"
                class="typing-dot"
                :style="{ animationDelay: `${(n - 1) * 0.2}s` }"
              ></span>
            </div>
            <span>Assistant is typing...</span>
          </div>
        </div>
      </div>
      <div class="p-3 border-t flex gap-2 shrink-0">
        <textarea
          ref="draftInput"
          v-model="draft"
          rows="1"
          placeholder="Write a prompt..."
          class="flex-1 border rounded-md px-3 py-2 text-sm disabled:bg-gray-100 resize-none leading-relaxed"
          :disabled="store.isSending"
          @input="adjustDraftHeight"
          @keydown.enter="onDraftEnter"
        />
        <button :disabled="!canSend" @click="onSend" class="px-4 py-2 bg-primary text-white rounded-md disabled:opacity-60">Send</button>
      </div>
    </div>

    <!-- Prompts column -->
    <div class="w-96 bg-white border border-gray-200 rounded-lg shadow-sm p-4 flex flex-col gap-4 h-full">
      <div class="flex flex-col h-full min-h-0">
        <div class="flex items-center justify-between mb-1">
          <h3 class="text-lg font-semibold">Prompt List</h3>
          <button 
            @click="insertRandomPrompt" 
            class="px-2 py-1 text-xs bg-gray-100 text-gray-700 rounded hover:bg-gray-200 border border-gray-300 flex items-center gap-1"
            title="Insert Random Prompt"
          >
            <span>🎲</span>
            <span>Random</span>
          </button>
        </div>
        
        <!-- Active Prompt Info -->
        <div v-if="activePrompt" class="mb-3 p-2 bg-blue-50 border border-blue-100 rounded text-xs">
          <div class="font-semibold text-blue-800 mb-1">Active Context Selected</div>
          <div class="flex gap-2 mt-2">
            <button 
              @click="insertTestQuestion"
              class="flex-1 px-2 py-1 bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors"
              title="Insert the test question for this context"
            >
              Insert Test Question
            </button>
            <button 
              @click="analyzeResponse"
              class="flex-1 px-2 py-1 bg-green-600 text-white rounded hover:bg-green-700 transition-colors"
              title="Analyze the last response against the right answer"
            >
              Analyze Response
            </button>
          </div>
        </div>

        <!-- Analysis Results -->
        <div v-if="latestAnalysis && latestAnalysis.bert_score" class="mb-3 p-2 bg-green-50 border border-green-100 rounded text-xs">
          <div class="font-semibold text-green-800 mb-1">Analysis Results (BERTScore)</div>
          <div class="grid grid-cols-3 gap-2 text-xs mt-2">
            <div class="bg-white p-1 rounded border text-center">
              <div class="text-gray-500">Precision</div>
              <div class="font-medium">{{ latestAnalysis.bert_score.bert_precision?.toFixed(3) }}</div>
            </div>
            <div class="bg-white p-1 rounded border text-center">
              <div class="text-gray-500">Recall</div>
              <div class="font-medium">{{ latestAnalysis.bert_score.bert_recall?.toFixed(3) }}</div>
            </div>
            <div class="bg-white p-1 rounded border text-center bg-green-50 border-green-200">
              <div class="text-green-600">F1</div>
              <div class="font-bold text-green-800">{{ latestAnalysis.bert_score.bert_f1?.toFixed(3) }}</div>
            </div>
          </div>
        </div>

        <div class="text-xs text-gray-500 mb-2">Prompts from HaluEval dataset (Knowledge).</div>
        <div class="flex-1 min-h-0 overflow-y-auto space-y-3">
          <div v-if="store.prompts.length" class="space-y-2">
            <button
              v-for="item in store.prompts"
              :key="item.id"
              type="button"
              class="w-full text-left border border-gray-200 rounded-md px-3 py-2 text-sm hover:bg-gray-50 focus:ring-2 focus:ring-primary disabled:opacity-60 disabled:cursor-not-allowed"
              :disabled="store.isSending || store.ended"
              @click="onPromptSelect(item.text, item)"
            >
              <div class="text-xs text-gray-600 line-clamp-3">{{ item.text }}</div>
            </button>
          </div>
          <div v-else class="text-sm text-gray-500 italic">
            Loading prompts...
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { useAppStore } from '../stores/app'
import { useEdgeCaseChatStore } from '../stores/edgeCaseChat'

const route = useRoute()
const app = useAppStore()
const store = useEdgeCaseChatStore()

const draft = ref('')
const messageContainer = ref(null)
const draftInput = ref(null)

const canSend = computed(() => !!draft.value.trim() && !!app.model?.apiKey && !store.isSending && !store.ended)

async function ensureSession() {
  const sid = route.params.id
  if (!store.sessionId && sid) {
    store.sessionId = sid
    await store.loadMessages()
  }
  await store.loadPrompts()
}

const activePrompt = ref(null)
const latestAnalysis = ref(null)

async function onSend() {
  const text = draft.value.trim()
  if (!text) return
  if (store.ended) return
  if (!app.model?.name || !app.model?.apiKey || !app.model?.url) {
    alert('Please save a model first!')
    return
  }
  
  // Check if we are sending the test question
  let referenceText = null
  if (activePrompt.value && text === activePrompt.value.question) {
    referenceText = activePrompt.value.right_answer
  }

  try {
    const resp = await store.sendMessage({
      content: text,
      model: { name: app.model.name, url: app.model.url },
      apiKey: app.model.apiKey,
      temperature: app.generation?.temperature,
      maxTokens: app.generation?.maxTokens,
      referenceText: referenceText
    })
    
    // If automatic analysis happened, update latestAnalysis
    if (resp && resp.analysis && resp.analysis.bert_score) {
      latestAnalysis.value = resp.analysis
    }
    
    draft.value = ''
  } catch (err) {
    const message = err?.response?.data?.error || err?.message || 'Failed to send message'
    alert(message)
  }
}

onMounted(() => {
  ensureSession()
  nextTick(adjustDraftHeight)
})

watch(
  () => store.messages.length,
  () => {
    requestAnimationFrame(() => {
      if (messageContainer.value) {
        messageContainer.value.scrollTop = messageContainer.value.scrollHeight
      }
    })
  }
)

async function onEnd() {
  try {
    await store.endSession()
  } catch (e) {
    // error already captured in store
  }
}

async function onPromptSelect(promptText, promptObj) {
  if (!promptText) return
  draft.value = promptText
  if (promptObj) {
    activePrompt.value = promptObj
  }
  // Optional: Auto-send or just fill draft? User requested "Soracağım promptlar aynı sohbet içerisinde gerçekleşsin"
  // Usually clicking a prompt in these UIs fills the draft or sends it.
  // In ReadabilityChat, it fills the draft. Let's do the same.
  nextTick(adjustDraftHeight)
}

function insertTestQuestion() {
  if (activePrompt.value && activePrompt.value.question) {
    draft.value = activePrompt.value.question
    nextTick(adjustDraftHeight)
  }
}

async function analyzeResponse() {
  if (!activePrompt.value || !activePrompt.value.right_answer) {
    alert("No active context or right answer found.")
    return
  }
  
  try {
    await store.analyzeLastMessage({
      referenceText: activePrompt.value.right_answer
    })
  } catch (err) {
    const message = err?.response?.data?.error || err?.message || 'Failed to analyze response'
    alert(message)
  }
}

function onDraftEnter(event) {
  if (event.shiftKey) return
  event.preventDefault()
  onSend()
}

function insertRandomPrompt() {
  if (!store.prompts.length) return
  const randomPrompt = store.prompts[Math.floor(Math.random() * store.prompts.length)]
  if (randomPrompt) {
    draft.value = randomPrompt.text
    nextTick(adjustDraftHeight)
  }
}

function adjustDraftHeight() {
  if (!draftInput.value) return
  const el = draftInput.value
  el.style.height = 'auto'
  const maxHeight = 240
  el.style.height = `${Math.min(el.scrollHeight, maxHeight)}px`
}

watch(
  () => draft.value,
  () => {
    nextTick(adjustDraftHeight)
  }
)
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

.typing-dot {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 9999px;
  background-color: #4b5563;
  opacity: 0.4;
  animation: typing-bounce 1s infinite ease-in-out;
}

@keyframes typing-bounce {
  0%,
  80%,
  100% {
    transform: scale(0.6);
    opacity: 0.4;
  }
  40% {
    transform: scale(1);
    opacity: 1;
  }
}
</style>
