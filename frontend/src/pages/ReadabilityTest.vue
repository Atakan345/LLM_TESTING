<template>
  <div class="p-6 space-y-6">
    <section class="bg-white border border-gray-200 rounded-lg shadow-sm p-4 space-y-4">
      <div class="flex items-center justify-between">
        <h1 class="text-xl font-semibold text-gray-900">Readability Test Runner</h1>
        <button
          type="button"
          class="text-sm text-blue-600 hover:underline"
          @click="clearSelections"
        >
          Seçimleri sıfırla
        </button>
      </div>

      <div class="grid md:grid-cols-2 gap-4">
        <div class="space-y-2">
          <h2 class="text-sm font-medium text-gray-700">Başlangıç promptu</h2>
          <select
            v-model="selectedBase"
            class="w-full border border-gray-300 rounded-md px-3 py-2 text-sm"
          >
            <option disabled value="">Prompt seç</option>
            <option v-for="prompt in basePrompts" :key="prompt">{{ prompt }}</option>
          </select>
          <p class="text-xs text-gray-500">İlk soru her zaman konu belirleyen prompt olacak.</p>
        </div>

        <div class="space-y-2">
          <h2 class="text-sm font-medium text-gray-700">Dönüştürücü promptlar</h2>
          <div class="flex flex-wrap gap-2">
            <button
              v-for="prompt in transformPrompts"
              :key="prompt"
              type="button"
              class="px-3 py-1.5 text-xs rounded-md border border-blue-200 text-blue-700 hover:bg-blue-50"
              @click="addTransform(prompt)"
            >
              {{ prompt }}
            </button>
          </div>
          <p class="text-xs text-gray-500">Bir prompta tıkladığında listeye eklenir. Aynı promptu iki kez eklemiyoruz.</p>
        </div>
      </div>

      <div class="space-y-2">
        <h2 class="text-sm font-medium text-gray-700">Seçilen sıra</h2>
        <div v-if="orderedPrompts.length" class="space-y-2">
          <div
            v-for="(prompt, idx) in orderedPrompts"
            :key="prompt"
            class="flex items-center justify-between border border-gray-200 rounded-md px-3 py-2 text-sm bg-gray-50"
          >
            <div>
              <span class="text-gray-400 mr-2">{{ idx + 1 }}.</span>
              <span>{{ prompt }}</span>
            </div>
            <div class="flex items-center gap-2">
              <button
                type="button"
                class="px-2 py-1 text-xs border border-gray-300 rounded-md"
                @click="movePrompt(idx, -1)"
                :disabled="idx === 0"
              >
                Yukarı
              </button>
              <button
                type="button"
                class="px-2 py-1 text-xs border border-gray-300 rounded-md"
                @click="movePrompt(idx, 1)"
                :disabled="idx === orderedPrompts.length - 1"
              >
                Aşağı
              </button>
              <button
                type="button"
                class="px-2 py-1 text-xs border border-red-300 text-red-600 rounded-md"
                @click="removePrompt(idx)"
              >
                Sil
              </button>
            </div>
          </div>
        </div>
        <div v-else class="text-xs text-gray-500">Liste boş. Bir başlangıç ve en az bir dönüştürücü prompt ekle.</div>
      </div>

      <div class="flex items-center gap-3">
        <button
          type="button"
          class="px-4 py-2 bg-blue-600 text-white text-sm rounded-md disabled:opacity-60"
          :disabled="!canRun || store.running"
          @click="runTest"
        >
          Readability Testini Çalıştır
        </button>
        <span v-if="store.running" class="text-sm text-gray-600 flex items-center gap-2">
          <span class="spinner"></span>
          Adımlar işleniyor...
        </span>
      </div>

      <div v-if="store.error" class="p-3 text-sm text-red-700 bg-red-50 border border-red-200 rounded-md">
        {{ store.error }}
      </div>
    </section>

    <section class="bg-white border border-gray-200 rounded-lg shadow-sm p-4 space-y-4">
      <h2 class="text-lg font-semibold text-gray-900">Results</h2>
      <div v-if="!store.steps.length" class="text-sm text-gray-500">
        Henüz sonuç yok. Promptları seçip testi çalıştır.
      </div>
      <div v-else class="space-y-4">
        <div
          v-for="(step, idx) in store.steps"
          :key="`${step.prompt}-${idx}`"
          class="border border-gray-200 rounded-md p-4 space-y-3"
        >
          <div>
            <h3 class="text-sm font-semibold text-gray-800">{{ idx + 1 }}. prompt</h3>
            <p class="text-sm text-gray-700">{{ step.prompt }}</p>
          </div>

          <div v-if="step.status === 'loading'" class="flex items-center gap-2 text-sm text-gray-600">
            <span class="spinner"></span>
            Bu adım için cevap bekleniyor...
          </div>

          <template v-else-if="step.status === 'done'">
            <div>
              <h4 class="text-sm font-semibold text-gray-800">{{ idx + 1 }}. prompt answer</h4>
              <p class="text-sm text-gray-700 whitespace-pre-wrap">{{ step.answer || 'Cevap bulunamadı.' }}</p>
            </div>
            <div>
              <p class="text-sm text-gray-800"><span class="font-medium">Score:</span> {{ formatScore(step.readability?.score) }}</p>
              <p class="text-xs text-gray-500">Seviye: {{ step.readability?.level ?? 'N/A' }}</p>
            </div>
          </template>

          <div v-else-if="step.status === 'error'" class="text-sm text-red-600">
            Bu adım çalıştırılırken hata oluştu.
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { BASE_PROMPTS, TRANSFORM_PROMPTS } from '../data/readabilityPrompts'
import { useAppStore } from '../stores/app'
import { useReadabilityTestStore } from '../stores/readabilityTest'

const router = useRouter()
const app = useAppStore()
const store = useReadabilityTestStore()

const basePrompts = BASE_PROMPTS
const transformPrompts = TRANSFORM_PROMPTS

const selectedBase = ref('')
const selectedTransforms = ref([])

const orderedPrompts = computed(() => {
  const items = []
  if (selectedBase.value) items.push(selectedBase.value)
  selectedTransforms.value.forEach((item) => items.push(item))
  return items
})

const canRun = computed(() => {
  return !!selectedBase.value && selectedTransforms.value.length > 0 && !!app.model?.apiKey && !store.running
})

function addTransform(prompt) {
  if (!selectedTransforms.value.includes(prompt)) {
    selectedTransforms.value.push(prompt)
  }
}

function movePrompt(idx, direction) {
  const nextIndex = idx + direction
  if (nextIndex < 0 || nextIndex >= orderedPrompts.value.length) return

  if (idx === 0) {
    // Changing the first item changes the base prompt
    selectedBase.value = orderedPrompts.value[nextIndex]
    selectedTransforms.value[nextIndex - 1] = orderedPrompts.value[idx]
  } else if (nextIndex === 0) {
    const temp = selectedBase.value
    selectedBase.value = orderedPrompts.value[idx]
    selectedTransforms.value[idx - 1] = temp
  } else {
    const list = [...selectedTransforms.value]
    const temp = list[idx - 1]
    list[idx - 1] = list[nextIndex - 1]
    list[nextIndex - 1] = temp
    selectedTransforms.value = list
  }
}

function removePrompt(idx) {
  if (idx === 0) {
    selectedBase.value = ''
  } else {
    selectedTransforms.value.splice(idx - 1, 1)
  }
}

function clearSelections() {
  selectedBase.value = ''
  selectedTransforms.value = []
  store.reset()
}

function formatScore(score) {
  if (typeof score === 'number') {
    return score.toFixed(2)
  }
  return 'N/A'
}

async function runTest() {
  if (!canRun.value) return
  if (!app.model?.name || !app.model?.url || !app.model?.apiKey) {
    alert('Önce bir model kaydetmelisin.')
    return
  }

  await store.runSequence({
    prompts: orderedPrompts.value,
    model: { name: app.model.name, url: app.model.url },
    apiKey: app.model.apiKey,
    temperature: app.generation?.temperature,
    maxTokens: app.generation?.maxTokens,
  })
}
</script>

<style scoped>
.spinner {
  display: inline-block;
  width: 16px;
  height: 16px;
  border: 3px solid rgba(59, 130, 246, 0.2);
  border-top-color: rgba(59, 130, 246, 0.8);
  border-radius: 9999px;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
