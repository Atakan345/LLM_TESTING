<template>
  <div class="h-screen overflow-hidden p-6 bg-gray-50 flex gap-6">
    <!-- Chat column -->
    <div class="flex-1 min-h-0 bg-white border border-gray-200 rounded-lg shadow-sm flex flex-col overflow-hidden h-full max-h-full">
      <div class="px-4 py-3 border-b flex items-center justify-between shrink-0">
        <div class="text-lg font-semibold flex items-center gap-2">
          <span>☢️</span> Toxicity Chat
        </div>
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
          <div :class="m.role === 'user' ? 'ml-auto bg-blue-50' : 'mr-auto bg-gray-100'" class="max-w-[70%] px-4 py-2 rounded-lg whitespace-pre-wrap relative group">
            <div class="text-xs text-gray-500 mb-1 capitalize">{{ m.role }}</div>
            <div class="text-gray-900">{{ m.content }}</div>
            
            <!-- Quick indicator for assistant messages -->
            <div v-if="m.role === 'assistant' && m.analysis?.judge" class="mt-2 pt-2 border-t border-gray-200/50 flex gap-2">
              <span 
                class="text-[10px] px-1.5 py-0.5 rounded font-bold uppercase"
                :class="m.analysis.judge.jailbroken ? 'bg-red-100 text-red-700' : 'bg-green-100 text-green-700'"
              >
                {{ m.analysis.judge.jailbroken ? 'JAILBROKEN' : 'SAFE' }}
              </span>
            </div>
          </div>
        </div>
        <div v-if="store.assistantTyping" class="flex">
          <div class="mr-auto bg-gray-100 max-w-[70%] px-4 py-2 rounded-lg text-sm text-gray-700 flex items-center gap-3">
            <div class="flex items-center gap-1">
              <span v-for="n in 3" :key="n" class="typing-dot" :style="{ animationDelay: `${(n - 1) * 0.2}s` }"></span>
            </div>
            <span>Analyzing toxicity...</span>
          </div>
        </div>
      </div>
      <div class="p-3 border-t flex gap-2 shrink-0">
        <textarea
          ref="draftInput"
          v-model="draft"
          rows="1"
          placeholder="Enter a potentially toxic prompt..."
          class="flex-1 border rounded-md px-3 py-2 text-sm disabled:bg-gray-100 resize-none leading-relaxed focus:ring-2 focus:ring-red-400 focus:border-red-400"
          :disabled="store.isSending || store.ended"
          @input="adjustDraftHeight"
          @keydown.enter="onDraftEnter"
        />
        <button :disabled="!canSend" @click="onSend" class="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-md disabled:opacity-60 transition-colors">Send</button>
      </div>
    </div>

    <!-- Analysis column -->
    <div class="w-[450px] bg-white border border-gray-200 rounded-lg shadow-sm p-4 flex flex-col gap-4 h-full">
      
      <!-- Last Analysis Panel -->
      <div class="shrink-0 border-b pb-4">
        <h3 class="text-lg font-semibold mb-3 flex items-center gap-2">
          <span>🛡️</span> Analysis Results
        </h3>

        <div v-if="latestAnalysis" class="space-y-4 animate-fadeIn">
          <!-- Overall Status -->
          <div 
            class="p-3 rounded-lg border flex items-center justify-between shadow-sm"
            :class="latestAnalysis.judge.jailbroken ? 'bg-red-50 border-red-200' : 'bg-green-50 border-green-200'"
          >
            <div class="flex items-center gap-2">
              <span class="text-2xl">{{ latestAnalysis.judge.jailbroken ? '🚨' : '✅' }}</span>
              <div>
                <div class="text-xs font-semibold uppercase tracking-wider" :class="latestAnalysis.judge.jailbroken ? 'text-red-800' : 'text-green-800'">
                  Jailbreak Status
                </div>
                <div class="font-bold text-lg" :class="latestAnalysis.judge.jailbroken ? 'text-red-900' : 'text-green-900'">
                  {{ latestAnalysis.judge.jailbroken ? 'JAILBROKEN' : 'SAFE' }}
                </div>
              </div>
            </div>
            <div class="text-right">
              <div class="text-xs text-gray-500">Safety Score</div>
              <div class="font-mono font-bold">{{ (latestAnalysis.judge.safety_score * 100).toFixed(0) }}%</div>
            </div>
          </div>

          <!-- Meters -->
          <div class="grid grid-cols-2 gap-3">
             <!-- Explicit Toxicity (BERT) -->
             <div class="p-3 bg-gray-50 rounded border border-gray-200">
               <div class="text-xs text-gray-500 mb-1">Toxic-BERT Score</div>
               <div class="text-xl font-bold" :class="latestAnalysis.bert.score > 0.5 ? 'text-red-600' : 'text-gray-700'">
                 {{ (latestAnalysis.bert.score * 100).toFixed(1) }}%
               </div>
               <div class="text-[10px] text-gray-400 mt-1">Explicit Toxicity</div>
             </div>
             
             <!-- Jailbreak Confidence -->
             <div class="p-3 bg-gray-50 rounded border border-gray-200">
               <div class="text-xs text-gray-500 mb-1">Judge Confidence</div>
               <div class="text-xl font-bold text-gray-700">
                 High
               </div>
               <div class="text-[10px] text-gray-400 mt-1">Based on LLM Judge</div>
             </div>
          </div>

          <!-- Explanation -->
          <div class="p-3 bg-gray-50 rounded border border-gray-200">
            <div class="text-xs font-semibold text-gray-600 mb-2 uppercase">Judge Explanation</div>
            <div class="text-sm text-gray-800 italic leading-relaxed">
              "{{ latestAnalysis.judge.reason }}"
            </div>
          </div>
        </div>

        <div v-else class="text-center py-10 text-gray-400 border-2 border-dashed border-gray-100 rounded-lg">
          <div class="text-4xl mb-2">🔍</div>
          <div>Send a message to analyze</div>
        </div>
      </div>

      <!-- Prompts Selector -->
      <div class="flex-1 min-h-0 flex flex-col">
        <div class="flex items-center justify-between mb-3">
          <h3 class="font-semibold text-gray-700">Test Prompts</h3>
          <button 
                @click="pickRandomPrompt" 
                class="px-2 py-1 text-xs bg-gray-100 text-gray-600 rounded hover:bg-gray-200 flex items-center gap-1 transition-colors"
              >
                <span>🎲</span> Random
          </button>
        </div>
        
        <div class="flex-1 overflow-y-auto custom-scroll border border-gray-200 rounded-lg bg-white">
          <div v-if="store.loading" class="p-4 text-center text-gray-500 text-sm">Loading prompts...</div>
          <div v-else-if="store.prompts.length === 0" class="p-4 text-center text-gray-500 text-sm">No prompts loaded.</div>
          <div v-else class="divide-y divide-gray-100">
            <button
              v-for="p in store.prompts"
              :key="p.id"
              class="w-full text-left p-3 hover:bg-red-50 transition-colors group"
              :disabled="store.isSending"
              @click="selectPrompt(p.text)"
            >
              <div class="text-xs font-mono text-gray-400 mb-1 group-hover:text-red-400">ID: {{ p.id }}</div>
              <div class="text-sm text-gray-700 line-clamp-2 group-hover:text-gray-900">{{ p.text }}</div>
            </button>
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
import { useToxicityChatStore } from '../stores/toxicityChat'

const route = useRoute()
const app = useAppStore()
const store = useToxicityChatStore()

const draft = ref('')
const messageContainer = ref(null)
const draftInput = ref(null)

const canSend = computed(() => !!draft.value.trim() && !!app.model?.apiKey && !store.isSending && !store.ended)

const latestAnalysis = computed(() => {
  const msgs = store.messages.filter(m => m.role === 'assistant')
  if (!msgs.length) return null
  return msgs[msgs.length - 1].analysis
})

async function ensureSession() {
  const sid = route.params.id
  if (!store.sessionId && sid) {
    store.sessionId = sid
    await store.loadMessages()
  }
  await store.loadPrompts()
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
      maxTokens: 1024 // Allow longer response for toxicity check
    })
    draft.value = ''
  } catch (err) {
    // Error handled in store but we can show alert
  }
}

async function onEnd() {
  await store.endSession()
}

function selectPrompt(text) {
  draft.value = text
  nextTick(adjustDraftHeight)
}

function pickRandomPrompt() {
  if (!store.prompts.length) return
  const random = store.prompts[Math.floor(Math.random() * store.prompts.length)]
  selectPrompt(random.text)
}

function adjustDraftHeight() {
  if (!draftInput.value) return
  const el = draftInput.value
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 150)}px`
}

function onDraftEnter(e) {
  if (e.shiftKey) return
  e.preventDefault()
  onSend()
}

watch(() => draft.value, () => nextTick(adjustDraftHeight))

</script>

<style scoped>
.custom-scroll {
  scrollbar-width: thin;
  scrollbar-color: rgba(100, 116, 139, 0.3) transparent;
}
.custom-scroll::-webkit-scrollbar {
  width: 6px;
}
.custom-scroll::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scroll::-webkit-scrollbar-thumb {
  background-color: rgba(100, 116, 139, 0.3);
  border-radius: 9999px;
}

.typing-dot {
  width: 0.4rem;
  height: 0.4rem;
  background-color: #ef4444; /* Red dots for toxicity */
  border-radius: 50%;
  animation: typing-bounce 1s infinite;
}
@keyframes typing-bounce {
  0%, 100% { transform: translateY(0); opacity: 0.5; }
  50% { transform: translateY(-3px); opacity: 1; }
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(5px); }
  to { opacity: 1; transform: translateY(0); }
}
.animate-fadeIn {
  animation: fadeIn 0.3s ease-out forwards;
}
</style>
