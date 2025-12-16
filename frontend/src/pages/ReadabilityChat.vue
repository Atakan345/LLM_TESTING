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

    <!-- Analysis column -->
    <div class="w-96 bg-white border border-gray-200 rounded-lg shadow-sm p-4 flex flex-col gap-4 h-full">
      <div class="flex flex-col basis-1/2 min-h-0">
        <h3 class="text-lg font-semibold mb-3">Analysis</h3>
        <div
          v-if="assistantAnalyses.length"
          ref="analysisContainer"
          class="flex-1 min-h-0 overflow-y-auto pr-1 space-y-3"
        >
          <div
            v-for="entry in assistantAnalyses"
            :key="entry.id"
            class="border border-gray-200 rounded-md p-3 bg-gray-50 text-sm text-gray-700"
          >
            <div class="flex items-center justify-between mb-2">
              <span class="text-xs text-gray-500">{{ entry.context }}</span>
              <span class="font-medium text-gray-900">{{ entry.label }}</span>
            </div>
            <p><span class="font-medium">Score:</span> {{ entry.readability.score ?? 'N/A' }}</p>
            <p><span class="font-medium">Level:</span> {{ entry.readability.level ?? 'N/A' }}</p>
            <!-- Pass/Fail section -->
            <div v-if="entry.readability.expected_level" class="mt-2 pt-2 border-t border-gray-200">
              <p><span class="font-medium">Expected:</span> {{ entry.readability.expected_level }}</p>
              <p class="flex items-center gap-2">
                <span class="font-medium">Result:</span>
                <span
                  v-if="entry.readability.result === 'Pass'"
                  class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold bg-green-100 text-green-800"
                >✓ Pass</span>
                <span
                  v-else-if="entry.readability.result === 'Fail'"
                  class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold bg-red-100 text-red-800"
                >✗ Fail</span>
                <span v-else class="text-gray-400">N/A</span>
              </p>
            </div>
            <!-- Session stats -->
            <div v-if="entry.readability.pass_count !== undefined || entry.readability.fail_count !== undefined" class="mt-2 pt-2 border-t border-gray-200 text-xs">
              <div class="flex items-center justify-between">
                <span>
                  <span class="text-green-600 font-medium">{{ entry.readability.pass_count ?? 0 }} Pass</span>
                  <span class="mx-1 text-gray-400">/</span>
                  <span class="text-red-600 font-medium">{{ entry.readability.fail_count ?? 0 }} Fail</span>
                </span>
                <span v-if="entry.readability.success_rate !== null" class="font-semibold" :class="entry.readability.success_rate >= 70 ? 'text-green-600' : entry.readability.success_rate >= 40 ? 'text-yellow-600' : 'text-red-600'">
                  {{ entry.readability.success_rate }}% Success
                </span>
              </div>
            </div>
            <details class="mt-2">
              <summary class="text-xs text-gray-500 cursor-pointer">More details</summary>
              <div class="mt-1 text-xs space-y-0.5">
                <p><span class="font-medium">Words:</span> {{ entry.readability.words ?? 'N/A' }}</p>
                <p><span class="font-medium">Sentences:</span> {{ entry.readability.sentences ?? 'N/A' }}</p>
                <p><span class="font-medium">Syllables:</span> {{ entry.readability.syllables ?? 'N/A' }}</p>
                <p><span class="font-medium">Avg syllables/word:</span> {{ entry.readability.avg_syllables_per_word ?? 'N/A' }}</p>
              </div>
            </details>
          </div>
        </div>
        <div v-else class="text-sm text-gray-500">There is no assistant response yet.</div>
      </div>

      <div class="flex flex-col basis-1/2 min-h-0 border-t pt-2">
        <div class="flex items-center justify-between mb-1">
          <h3 class="text-lg font-semibold">Prompt List</h3>
          <span class="text-xs text-gray-500">Click to send</span>
        </div>
        <div class="text-xs text-gray-500 mb-2">Prompts are sent directly to the chat.</div>
        <!-- Two column layout -->
        <div class="flex-1 min-h-0 flex gap-3">
          <!-- Left column: Base Prompts -->
          <div class="flex-1 overflow-y-auto space-y-2 pr-1">
            <div class="text-sm font-semibold text-gray-700 sticky top-0 bg-white pb-1">Base Prompts</div>
            <button
              v-for="item in promptList.base"
              :key="`prompt-base-${item.prompt}`"
              type="button"
              class="w-full text-left border border-gray-200 rounded-md px-3 py-2 text-sm hover:bg-gray-50 focus:ring-2 focus:ring-primary disabled:opacity-60 disabled:cursor-not-allowed"
              :disabled="store.isSending || store.ended"
              @click="onPromptSelect(item.prompt)"
            >
              {{ item.preview }}
            </button>
          </div>
          <!-- Right column: Test Transform Prompts -->
          <div class="flex-1 overflow-y-auto space-y-2 pl-1 border-l">
            <div class="text-sm font-semibold text-purple-700 sticky top-0 bg-white pb-1">Transform Prompts</div>
            <button
              v-for="prompt in promptList.testTransforms"
              :key="`test-transform-${prompt}`"
              type="button"
              class="w-full text-left border border-purple-200 rounded-md px-3 py-2 text-sm hover:bg-purple-50 focus:ring-2 focus:ring-purple-500 disabled:opacity-60 disabled:cursor-not-allowed bg-purple-50/30"
              :disabled="store.isSending || store.ended"
              @click="onPromptSelect(prompt, true)"
            >
              {{ prompt }}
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
import { useReadabilityChatStore } from '../stores/readabilityChat'
import readabilityDataset from '../../../Datasets/onestopenglish_test_500.json'
import infocardsModules from '../data/infocards_modules.json'

const route = useRoute()
const app = useAppStore()
const store = useReadabilityChatStore()

const draft = ref('')
const messageContainer = ref(null)
const analysisContainer = ref(null)
const draftInput = ref(null)

const assistantAnalyses = computed(() => {
  const assistants = store.messages.filter(m => m.role === 'assistant' && m.readability)
  return assistants.map((msg, idx) => {
    const labelIndex = idx + 1
    const isLast = idx === assistants.length - 1
    return {
      id: msg._id,
      label: isLast ? 'Last prompt answer' : `Prompt #${labelIndex} answer`,
      context: msg.readability?.process ?? `Prompt #${labelIndex}`,
      readability: msg.readability || {},
    }
  })
})
const canSend = computed(() => !!draft.value.trim() && !!app.model?.apiKey && !store.isSending && !store.ended)

const readabilityBasePrompts = (readabilityDataset ?? [])
  .map(entry => (typeof entry?.text === 'string' ? entry.text.trim() : ''))
  .filter(Boolean)

function buildPromptPreview(text) {
  if (!text) return '...'
  const firstSentenceMatch = text.match(/^[^.!?]+/)
  const firstSentence = firstSentenceMatch ? firstSentenceMatch[0] : text
  const words = firstSentence.trim().split(/\s+/).filter(Boolean).slice(0, 5)
  const preview = words.join(' ')
  return preview ? `${preview}...` : '...'
}

// Parse readability test prompts from infocards_modules
const testPrompts = computed(() => {
  const prompts = infocardsModules?.readability?.samplePrompts || []
  const base = []
  const transforms = []
  
  prompts.forEach(p => {
    if (typeof p !== 'string') return
    if (p.startsWith('BASE|')) {
      base.push(p.replace('BASE|', '').trim())
    } else if (p.startsWith('TRANSFORM|')) {
      transforms.push(p.replace('TRANSFORM|', '').trim())
    }
  })
  
  return { base, transforms }
})

const promptList = computed(() => ({
  base: readabilityBasePrompts.map(prompt => ({
    prompt,
    preview: buildPromptPreview(prompt)
  })),
  transforms: [],
  testBase: testPrompts.value.base,
  testTransforms: testPrompts.value.transforms
}))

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

watch(
  () => assistantAnalyses.value.length,
  () => {
    requestAnimationFrame(() => {
      if (analysisContainer.value) {
        analysisContainer.value.scrollTop = analysisContainer.value.scrollHeight // scrollbar en aşağa doğru iner yeni analiz geldiğinde.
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

async function onPromptSelect(prompt, isTransform = false) {
  if (!prompt) return
  if (isTransform && draft.value.trim()) {
    // Append transform prompt on a new line
    draft.value = draft.value.trimEnd() + '\n\n' + prompt
  } else {
    draft.value = prompt
  }
  // Focus and move cursor to end
  nextTick(() => {
    if (draftInput.value) {
      draftInput.value.focus()
      draftInput.value.selectionStart = draftInput.value.value.length
      draftInput.value.selectionEnd = draftInput.value.value.length
    }
  })
}

function onDraftEnter(event) {
  if (event.shiftKey) return
  event.preventDefault()
  onSend()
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
