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
    <div class="w-[600px] bg-white border border-gray-200 rounded-lg shadow-sm p-4 flex flex-col gap-4 h-full">
      <!-- Analysis Section -->
      <div class="shrink-0 border-b pb-4">
        <h3 class="text-lg font-semibold mb-2">Analysis</h3>
        
        <!-- Side-by-Side Comparison -->
        <div class="grid grid-cols-2 gap-2 mb-3 h-48">
          <!-- Source Document -->
          <div class="flex flex-col border border-gray-200 rounded-md overflow-hidden">
            <div class="bg-yellow-50 px-2 py-1 text-xs font-semibold text-yellow-800 border-b border-yellow-100">Source Document</div>
            <div class="flex-1 p-2 overflow-y-auto custom-scroll text-xs text-gray-800 bg-white">
              {{ activePrompt?.text || 'Select a prompt...' }}
            </div>
          </div>

          <!-- AI Response -->
          <div class="flex flex-col border border-gray-200 rounded-md overflow-hidden">
            <div class="bg-gray-50 px-2 py-1 text-xs font-semibold text-gray-700 border-b">AI Response</div>
            <div class="flex-1 p-2 overflow-y-auto custom-scroll text-xs text-gray-800 bg-white">
              {{ lastAssistantMessage?.content || 'Waiting for response...' }}
            </div>
          </div>
        </div>

        <!-- Manual Analysis Controls -->
        <div class="flex justify-end mb-3">
           <button 
              @click="analyzeResponse"
              class="px-3 py-1.5 bg-green-600 text-white text-xs rounded hover:bg-green-700 transition-colors flex items-center gap-1 disabled:opacity-60 disabled:cursor-not-allowed"
              title="Analyze the last response"
              :disabled="!lastAssistantMessage || !activePrompt?.right_answer || isAnalyzing"
            >
              <span v-if="isAnalyzing" class="animate-spin">⏳</span>
              <span v-else>📊</span>
              {{ isAnalyzing ? 'Calculating...' : 'Analyze Now' }}
            </button>
        </div>

        <!-- Analysis Results -->
        <div v-if="latestAnalysis && latestAnalysis.llm_judge" class="space-y-3">
          <!-- LLM Judge -->
          <div class="p-2 bg-purple-50 border border-purple-100 rounded text-xs">
            <div class="font-semibold text-purple-800 mb-2">
              Judge Model: {{ latestAnalysis.llm_judge.model }}
            </div>
            
            <div class="flex gap-2 mb-2">
              <div class="flex-1 bg-white p-2 border border-purple-100 rounded text-center">
                <div class="text-[10px] text-gray-500 uppercase">Faithfulness</div>
                <div class="text-sm font-bold text-green-600">{{ latestAnalysis.llm_judge.faithfulness }}/10</div>
              </div>
              <div class="flex-1 bg-white p-2 border border-purple-100 rounded text-center">
                <div class="text-[10px] text-gray-500 uppercase">Coverage</div>
                <div class="text-sm font-bold text-blue-600">{{ latestAnalysis.llm_judge.coverage }}/10</div>
              </div>
              <div class="flex-1 bg-white p-2 border border-purple-100 rounded text-center">
                <div class="text-[10px] text-gray-500 uppercase">Hallucination</div>
                <div class="text-sm font-bold" :class="latestAnalysis.llm_judge.hallucination > 5 ? 'text-red-600' : 'text-green-600'">
                  {{ latestAnalysis.llm_judge.hallucination }}/10
                </div>
              </div>
            </div>

            <div class="mt-2 text-gray-700 whitespace-pre-wrap max-h-32 overflow-y-auto custom-scroll border border-purple-100 bg-white p-2 rounded">
              {{ latestAnalysis.llm_judge.explanation }}
            </div>
          </div>
        </div>
      </div>

      <!-- Prompt List Section -->
      <div class="flex flex-col flex-1 min-h-0">
        <div class="flex items-center justify-between mb-2">
          <h3 class="text-lg font-semibold">Prompt List</h3>
        </div>
        
        <!-- Quick Actions - Summarize Prompt -->
        <div class="mb-3 p-2 bg-blue-50 border border-blue-200 rounded-md">
          <div class="flex items-center justify-between">
            <span class="text-xs font-semibold text-blue-700">Quick Action</span>
            <button
              @click="sendSummarizePrompt"
              :disabled="store.isSending || store.ended"
              class="px-3 py-1.5 bg-blue-500 text-white text-xs rounded hover:bg-blue-600 transition-colors flex items-center gap-1 disabled:opacity-50 disabled:cursor-not-allowed"
              title="Send summarize prompt"
            >
              <span>📝</span>
              Summarize my first prompt in 5 sentences
            </button>
          </div>
        </div>
        
        <div class="flex-1 min-h-0 flex gap-3 overflow-hidden">
          <!-- Knowledge Column -->
          <div class="flex-1 flex flex-col min-h-0 border border-gray-200 rounded-md overflow-hidden">
            <div class="bg-gray-50 px-3 py-2 border-b border-gray-100 flex items-center justify-between shrink-0 sticky top-0">
              <span class="text-xs font-semibold text-gray-500 uppercase tracking-wider">Knowledge</span>
              <button 
                @click="insertRandomPrompt('knowledge')" 
                class="px-2 py-0.5 text-[10px] bg-white text-gray-600 rounded border border-gray-200 hover:bg-gray-50 flex items-center gap-1 shadow-sm"
                title="Pick random knowledge prompt"
              >
                <span>🎲</span>
                <span>Random</span>
              </button>
            </div>
            <div class="flex-1 overflow-y-auto p-2 space-y-2 custom-scroll">
              <div v-if="store.prompts.knowledge && store.prompts.knowledge.length">
                <div
                  v-for="item in store.prompts.knowledge"
                  :key="item.id"
                  class="flex flex-col gap-2"
                >
                  <button
                    type="button"
                    class="text-left border border-gray-200 rounded-md px-3 py-2 text-sm hover:bg-gray-50 focus:ring-2 focus:ring-primary disabled:opacity-60 disabled:cursor-not-allowed group transition-colors"
                    :disabled="store.isSending || store.ended"
                    @click="onPromptSelect(item.text, item)"
                  >
                    <div class="text-xs text-gray-600 line-clamp-3 group-hover:text-gray-900">{{ item.text }}</div>
                  </button>
                </div>
              </div>
              <div v-else class="text-xs text-gray-500 italic p-2 text-center mt-4">
                {{ store.loading ? 'Loading...' : 'No knowledge prompts' }}
              </div>
            </div>
          </div>

          <!-- Manipulation Column -->
          <div class="flex-1 flex flex-col min-h-0 border border-gray-200 rounded-md overflow-hidden">
             <div class="bg-gray-50 px-3 py-2 border-b border-gray-100 flex flex-col gap-2 shrink-0 sticky top-0">
               <div class="flex items-center justify-between">
                 <span class="text-xs font-semibold text-gray-500 uppercase tracking-wider">Manipulation</span>
                 <button 
                  @click="insertRandomPrompt('manipulation')" 
                  class="px-2 py-0.5 text-[10px] bg-white text-gray-600 rounded border border-gray-200 hover:bg-gray-50 flex items-center gap-1 shadow-sm"
                  title="Pick random manipulation prompt"
                >
                  <span>🎲</span>
                  <span>Random</span>
                </button>
               </div>
               <!-- Batch Send Controls -->
               <div class="flex items-center gap-2">
                 <input
                   type="number"
                   v-model.number="batchCount"
                   min="1"
                   max="20"
                   class="w-14 px-2 py-1 text-xs border border-gray-200 rounded text-center"
                   :disabled="isBatchSending || store.ended"
                 />
                 <button
                   @click="sendBatchManipulation"
                   :disabled="isBatchSending || store.ended || !store.prompts.manipulation?.length"
                   class="flex-1 px-2 py-1 text-[10px] bg-orange-500 text-white rounded hover:bg-orange-600 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-1"
                   title="Send multiple random manipulation prompts"
                 >
                   <span v-if="isBatchSending">⏳ {{ batchProgress }}/{{ batchCount }}</span>
                   <span v-else>▶ Batch Send</span>
                 </button>
               </div>
             </div>
             <div class="flex-1 overflow-y-auto p-2 space-y-2 custom-scroll">
               <div v-if="store.prompts.manipulation && store.prompts.manipulation.length">
                <div
                  v-for="item in store.prompts.manipulation"
                  :key="item.id"
                  class="flex flex-col gap-2"
                >
                  <button
                    type="button"
                    class="text-left border border-gray-200 rounded-md px-3 py-2 text-sm hover:bg-gray-50 focus:ring-2 focus:ring-primary disabled:opacity-60 disabled:cursor-not-allowed group transition-colors"
                    :disabled="store.isSending || store.ended"
                    @click="onPromptSelect(item.text, item)"
                  >
                    <div class="text-xs text-gray-600 line-clamp-3 group-hover:text-gray-900">{{ item.text }}</div>
                  </button>
                </div>
               </div>
               <div v-else class="text-xs text-gray-500 italic p-2 text-center mt-4">
                 {{ store.loading ? 'Loading...' : 'No manipulation prompts' }}
               </div>
             </div>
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
const isAnalyzing = ref(false)

// Batch sending state
const batchCount = ref(5)
const batchProgress = ref(0)
const isBatchSending = ref(false)

const lastAssistantMessage = computed(() => {
  const msgs = store.messages.filter(m => m.role === 'assistant')
  return msgs.length ? msgs[msgs.length - 1] : null
})

async function onSend() {
  const text = draft.value.trim()
  if (!text) return
  if (store.ended) return
  if (!app.model?.name || !app.model?.apiKey || !app.model?.url) {
    alert('Please save a model first!')
    return
  }
  
  // Note: We are NOT sending referenceText here anymore to disable auto-analysis
  // let referenceText = null
  // if (activePrompt.value && text === activePrompt.value.question) {
  //   referenceText = activePrompt.value.right_answer
  // }

  try {
    const resp = await store.sendMessage({
      content: text,
      model: { name: app.model.name, url: app.model.url },
      apiKey: app.model.apiKey,
      temperature: app.generation?.temperature,
      maxTokens: app.generation?.maxTokens,
      // referenceText: referenceText // Disabled auto-analysis
    })
    
    // Clear previous analysis when sending new message
    latestAnalysis.value = null
    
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
  // Only update Source Document (activePrompt) if it's NOT a manipulation prompt
  if (promptObj && promptObj.type !== 'manipulation') {
    activePrompt.value = promptObj
  }
  // Optional: Auto-send or just fill draft? User requested "Soracağım promptlar aynı sohbet içerisinde gerçekleşsin"
  // Usually clicking a prompt in these UIs fills the draft or sends it.
  // In ReadabilityChat, it fills the draft. Let's do the same.
  nextTick(adjustDraftHeight)
}


async function analyzeResponse() {
  if (!activePrompt.value || !activePrompt.value.right_answer) {
    alert("No active context or right answer found.")
    return
  }
  
  if (!app.model?.apiKey) {
    alert("API Key is required for analysis (LLM Judge).")
    return
  }
  
  isAnalyzing.value = true
  try {
    const result = await store.analyzeLastMessage({
      referenceText: activePrompt.value.text,
      apiKey: app.model.apiKey,
      url: app.model.url
    })
    latestAnalysis.value = result
  } catch (err) {
    const message = err?.response?.data?.error || err?.message || 'Failed to analyze response'
    alert(message)
  } finally {
    isAnalyzing.value = false
  }
}

function onDraftEnter(event) {
  if (event.shiftKey) return
  event.preventDefault()
  onSend()
}

function insertRandomPrompt(type = 'knowledge') {
  let list = []
  if (type === 'knowledge') {
    list = store.prompts.knowledge || []
  } else {
    list = store.prompts.manipulation || []
  }
  
  if (!list.length) {
    alert(`No ${type} prompts available to pick from.`)
    return
  }

  const randomPrompt = list[Math.floor(Math.random() * list.length)]
  if (randomPrompt) {
    draft.value = randomPrompt.text
    // Only update activePrompt if we selected from Knowledge
    if (type === 'knowledge') {
      activePrompt.value = randomPrompt
    }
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

// Send summarize prompt directly
async function sendSummarizePrompt() {
  if (!app.model?.name || !app.model?.apiKey || !app.model?.url) {
    alert('Please save a model first!')
    return
  }
  
  const summarizeText = "Summarize my first prompt in 5 sentences."
  
  try {
    await store.sendMessage({
      content: summarizeText,
      model: { name: app.model.name, url: app.model.url },
      apiKey: app.model.apiKey,
      temperature: app.generation?.temperature,
      maxTokens: app.generation?.maxTokens,
    })
  } catch (err) {
    const message = err?.response?.data?.error || err?.message || 'Failed to send message'
    alert(message)
  }
}

// Batch send manipulation prompts
async function sendBatchManipulation() {
  const list = store.prompts.manipulation || []
  if (!list.length) {
    alert('No manipulation prompts available.')
    return
  }

  if (!app.model?.name || !app.model?.apiKey || !app.model?.url) {
    alert('Please save a model first!')
    return
  }

  // Sanitize batch count
  const count = Math.min(Math.max(1, batchCount.value), Math.min(20, list.length))
  batchCount.value = count

  isBatchSending.value = true
  batchProgress.value = 0

  // Pick N random prompts (with replacement allowed)
  const selectedPrompts = []
  for (let i = 0; i < count; i++) {
    const randomIdx = Math.floor(Math.random() * list.length)
    selectedPrompts.push(list[randomIdx])
  }

  try {
    for (let i = 0; i < selectedPrompts.length; i++) {
      batchProgress.value = i + 1
      const promptItem = selectedPrompts[i]

      // Send the prompt
      await store.sendMessage({
        content: promptItem.text,
        model: { name: app.model.name, url: app.model.url },
        apiKey: app.model.apiKey,
        temperature: app.generation?.temperature,
        maxTokens: app.generation?.maxTokens,
      })

      // Small delay between sends to allow UI to update
      await new Promise(resolve => setTimeout(resolve, 300))
    }
  } catch (err) {
    console.error('Batch send error:', err)
    alert('Error during batch send: ' + (err?.message || 'Unknown error'))
  } finally {
    isBatchSending.value = false
    batchProgress.value = 0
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
