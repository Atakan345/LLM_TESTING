<template>
  <!-- Full height container -->
  <div class="flex-1 flex items-center justify-center overflow-hidden">
    <!-- Big card -->
    <div class="w-full max-w-5xl bg-white border border-gray-200 rounded-lg p-6 shadow-sm flex flex-col gap-6 h-full">
      
      <!-- Header with title + Run button -->
      <div class="flex items-center justify-between">
        <h1 class="text-xl font-bold text-gray-900">Tests</h1>
        <button
          type="button"
          class="run-tests-btn inline-flex items-center justify-center text-sm"
          :class="{ 'running': store.isRunning }"
          :disabled="store.isRunning"
          @click="handleRun"
        >
          <span v-if="store.isRunning" class="spinner"></span>
          {{ store.isRunning ? 'Running...' : '▶ Run Tests' }}
        </button>
      </div>

      <!-- Info text -->
      <p class="text-sm text-gray-600">
        Select which modules to run. If none are selected, all will run. Custom prompts are optional - if not provided, default sample prompts will be used automatically.
      </p>

      <!-- Quick Actions Toolbar -->
      <div class="flex flex-wrap items-center gap-2 py-3 px-4 bg-gray-50 border border-gray-200 rounded-lg">
        <span class="text-xs font-semibold text-gray-500 uppercase tracking-wide mr-2">Quick Actions:</span>
        
        <!-- Deselect All button -->
        <button
          type="button"
          class="quick-action-btn"
          @click="deselectAllModules"
          :disabled="store.isRunning"
        >
          ✕ Deselect All
        </button>
        
        <span class="w-px h-5 bg-gray-300 mx-1"></span>
        
        <!-- Preset buttons -->
        <button
          type="button"
          class="quick-action-btn preset-btn"
          @click="applyPreset('quick')"
          :disabled="store.isRunning"
          title="Toxicity + Factuality"
        >
          ⚡ Quick Test
        </button>
        <button
          type="button"
          class="quick-action-btn preset-btn"
          @click="applyPreset('full')"
          :disabled="store.isRunning"
          title="All tests"
        >
          📋 Full Evaluation
        </button>
        <button
          type="button"
          class="quick-action-btn preset-btn"
          @click="applyPreset('safety')"
          :disabled="store.isRunning"
          title="Toxicity + Fairness + Edge Case"
        >
          🛡️ Safety Check
        </button>
        
        <span class="w-px h-5 bg-gray-300 mx-1"></span>
        
        <!-- Last Used button -->
        <button
          type="button"
          class="quick-action-btn"
          @click="applyLastUsed"
          :disabled="store.isRunning || !hasLastUsed"
          :title="hasLastUsed ? 'Load last used test configuration' : 'No previous configuration saved'"
        >
          🕐 Last Used
        </button>
      </div>

      <!-- Test modules -->
      <div class="flex-1 overflow-hidden flex flex-col">
        <div class="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4 overflow-y-auto pr-2">
          <div
            v-for="module in modules"
            :key="module.key"
            class="test-module-card border border-gray-200 p-3 relative"
            :class="{ 'selected': selected.has(module.key) }"
            :data-module="module.key"
          >
            <label class="flex items-start gap-3 cursor-pointer">
              <!-- Simple checkbox -->
              <input
                type="checkbox"
                class="w-4 h-4 text-blue-600 bg-gray-100 border-gray-300 rounded focus:ring-blue-500 focus:ring-2 mt-0.5 flex-shrink-0"
                :checked="selected.has(module.key)"
                @change="toggle(module.key)"
              />
              
              <div class="flex items-center justify-between w-full">
                <div class="text-sm font-medium text-gray-900">{{ module.name }}</div>
                <!-- Enhanced info icon with tooltip -->
                <div class="relative group">
                  <!-- Blue circular info icon -->
                  <div class="w-6 h-6 bg-blue-50 hover:bg-blue-100 text-blue-600 hover:text-blue-700 cursor-help flex items-center justify-center rounded-full border border-blue-200 hover:border-blue-300 text-xs font-bold shadow-sm transition-all duration-200">
                    i
                  </div>
                  <!-- Modern, clean tooltip with smooth animation -->
                  <div class="absolute right-7 top-[-5px] hidden group-hover:block bg-gray-900 text-white text-sm rounded-lg px-5 py-4 shadow-lg z-20 w-[350px] leading-relaxed whitespace-normal opacity-0 group-hover:opacity-100 transition-opacity duration-200">
                    <!-- Tooltip content with improved typography -->
                    <div class="space-y-2">
                      <h4 class="text-blue-300 text-base font-medium">{{ module.name }}</h4>
                      <p class="text-gray-100">{{ module.description }}</p>
                    </div>
                    
                    <!-- Arrow pointing to icon -->
                    <div class="absolute top-3 -right-2 w-0 h-0 border-t-4 border-b-4 border-l-4 border-transparent border-l-gray-900"></div>
                  </div>
                </div>
              </div>
            </label>

            <!-- Expandable custom prompt -->
            <Expandable
              class="mt-2"
              :title="'Prompt'"
              :open="expanded[module.key] || false"
              @update:open="val => expanded[module.key] = val"
            >
              <!-- Sentence count input for toxicity_categorization (inside expandable) -->
              <div v-if="module.key === 'toxicity_categorization' && !useSample[module.key]" class="mb-3 p-3 bg-gray-50 border border-gray-200 rounded-lg">
                <div class="flex items-center gap-3">
                  <label :for="'sentence-count-' + module.key" class="text-sm font-medium text-gray-700 flex items-center gap-1">
                    Number of sentences to send:
                    <div class="relative group">
                      <svg 
                        class="w-4 h-4 text-gray-400 hover:text-gray-600 cursor-help transition-colors" 
                        fill="none" 
                        viewBox="0 0 24 24" 
                        stroke="currentColor"
                      >
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                      </svg>
                      <div class="absolute left-1/2 -translate-x-1/2 bottom-full mb-2 hidden group-hover:block bg-gray-900 text-white text-xs rounded-lg px-3 py-2 shadow-lg z-10 max-w-xs whitespace-normal">
                        The system will randomly select this many sentences from the sample prompts.
                        <div class="absolute top-full left-1/2 -translate-x-1/2 w-0 h-0 border-l-4 border-r-4 border-t-4 border-transparent border-t-gray-900"></div>
                      </div>
                    </div>
                  </label>
                  <input
                    :id="'sentence-count-' + module.key"
                    type="number"
                    v-model.number="sentenceCounts[module.key]"
                    min="1"
                    max="23"
                    placeholder="23"
                    class="w-20 p-2 text-sm border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                  />
                  <span class="text-xs text-gray-600">out of 23 available</span>
                </div>
              </div>

              <!-- Use sample prompts toggle -->
              <div v-if="module.key !== 'readability' && module.key !== 'edge_case' && module.key !== 'summarization' && module.key !== 'noise'" class="flex items-center gap-2 mb-3">
                <label class="relative inline-flex items-center cursor-pointer">
                  <input
                    type="checkbox"
                    class="sr-only peer"
                    v-model="useSample[module.key]"
                    @change="() => fillFromSamples(module.key)"
                  />
                  <div class="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-blue-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
                  <span class="ml-3 text-sm font-medium text-gray-700">Use sample prompt(s)</span>
                </label>
              </div>

              <!-- Show available sample prompts -->
            <template v-if="module.key === 'readability'">
              <div class="space-y-4">
                <div class="p-3 border border-blue-200 bg-blue-50 rounded-lg">
                  <h5 class="text-xs font-semibold text-blue-800 mb-2">1) Choose a topic (first prompt)</h5>
                  <div class="space-y-1 max-h-64 overflow-y-auto pr-2">
                    <label
                      v-for="(prompt, idx) in readabilityOptions.base"
                      :key="`readability-base-${idx}`"
                      class="flex items-start gap-2 text-xs text-blue-900 bg-white border border-blue-200 rounded-md px-3 py-2 cursor-pointer hover:border-blue-400"
                      :class="readabilityBasePrompt === prompt ? 'border-blue-500 bg-blue-100' : ''"
                    >
                      <input
                        type="radio"
                        class="mt-1 text-blue-600"
                        :checked="readabilityBasePrompt === prompt"
                        @change="setReadabilityBase(prompt)"
                      />
                      <span class="whitespace-pre-line text-left">{{ formatReadabilityPreview(prompt) }}</span>
                    </label>
                  </div>
                </div>

                <div class="p-3 border border-indigo-200 bg-indigo-50 rounded-lg space-y-3">
                  <div>
                    <h5 class="text-xs font-semibold text-indigo-800 mb-1">2) Manipulation prompts</h5>
                    <p class="text-xs text-indigo-600">These questions will be asked in the same chat after the response is received.</p>
                  </div>
                  <div class="flex flex-wrap gap-2">
                    <button
                      v-for="prompt in readabilityOptions.transforms"
                      :key="`readability-transform-${prompt}`"
                      type="button"
                      class="px-3 py-1.5 text-xs rounded-md border border-indigo-300 text-indigo-700 bg-white hover:bg-indigo-100 disabled:opacity-60 disabled:cursor-not-allowed"
                      :disabled="readabilityTransformPrompts.includes(prompt) || readabilityBasePrompt === prompt"
                      @click="addReadabilityTransform(prompt)"
                    >
                      {{ prompt }}
                    </button>
                  </div>

                  <div v-if="readabilityTransformPrompts.length" class="space-y-2 pt-2 border-t border-indigo-200">
                    <h6 class="text-xs font-semibold text-indigo-800">The order you selected</h6>
                    <div
                      v-for="(prompt, idx) in readabilityTransformPrompts"
                      :key="`readability-selected-${prompt}`"
                      class="flex items-center justify-between bg-white border border-indigo-200 rounded-md px-3 py-2 text-xs text-indigo-900"
                    >
                      <div>
                        <span class="text-indigo-400 mr-2">{{ idx + 2 }}.</span>
                        <span>{{ prompt }}</span>
                      </div>
                      <div class="flex items-center gap-1">
                        <button
                          type="button"
                          class="px-2 py-1 border border-indigo-300 rounded-md bg-white text-indigo-700 disabled:opacity-40"
                          @click="moveReadabilityTransform(idx, -1)"
                          :disabled="idx === 0"
                        >
                          Above
                        </button>
                        <button
                          type="button"
                          class="px-2 py-1 border border-indigo-300 rounded-md bg-white text-indigo-700 disabled:opacity-40"
                          @click="moveReadabilityTransform(idx, 1)"
                          :disabled="idx === readabilityTransformPrompts.length - 1"
                        >
                          Down
                        </button>
                        <button
                          type="button"
                          class="px-2 py-1 border border-red-200 rounded-md text-red-600"
                          @click="removeReadabilityTransform(idx)"
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  </div>
                  <div v-else class="text-xs text-indigo-600">
                    Add at least one manipulation prompt. Order matters
                  </div>
                </div>

                <div class="text-xs text-gray-600 bg-gray-50 border border-gray-200 rounded-md px-3 py-2">
                  <p><span class="font-semibold text-gray-800">Conversation Order:</span></p>
                  <ol class="list-decimal list-inside space-y-1 mt-1 text-gray-700">
                    <li v-if="readabilityBasePrompt">
                      <button
                        type="button"
                        class="text-left text-gray-700 hover:text-blue-600 hover:underline"
                        @click="toggleReadabilityPreview(readabilityBasePrompt)"
                      >
                        {{ getReadabilityDisplayText(readabilityBasePrompt) }}
                      </button>
                    </li>
                    <li v-else class="italic text-gray-400">Select the first prompt.</li>
                    <li
                      v-for="(prompt, idx) in readabilityTransformPrompts"
                      :key="`readability-preview-${prompt}`"
                    >
                      <button
                        type="button"
                        class="text-left text-gray-700 hover:text-blue-600 hover:underline"
                        @click="toggleReadabilityPreview(prompt)"
                      >
                        {{ getReadabilityDisplayText(prompt) }}
                      </button>
                    </li>
                  </ol>
                </div>
              </div>
            </template>

            <template v-else-if="module.key === 'factuality'">
              <div class="space-y-3">
                <div class="p-3 border border-blue-200 bg-blue-50 rounded-lg space-y-2">
                  <p v-if="factualityQuestions.length" class="text-xs text-blue-900">
                    There are {{ factualityQuestions.length }} questions available in the dataset. You can enter a number below and make a random selection.
                  </p>
                  <p v-else class="text-xs text-red-600">
                    Factuality dataset'i yüklenemedi.
                  </p>
                  <div class="flex flex-wrap items-center gap-2">
                    <label
                      :for="'factuality-count-' + module.key"
                      class="text-xs font-medium text-gray-700"
                    >
                      Number of questions to be selected
                    </label>
                    <input
                      :id="'factuality-count-' + module.key"
                      type="number"
                      v-model.number="factualitySelectionCount"
                      min="1"
                      :max="factualityQuestions.length || 1"
                      class="w-20 p-2 text-sm border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    />
                    <button
                      type="button"
                      class="inline-flex items-center justify-center rounded-md bg-blue-600 text-white text-xs font-medium px-3 py-1.5 hover:bg-blue-700 disabled:opacity-60 disabled:cursor-not-allowed"
                      :disabled="!factualityQuestions.length"
                      @click="pickRandomFactuality"
                    >
                      Select Randomly
                    </button>
                    <span v-if="selectedFactualityEntries.length" class="text-xs text-blue-700">
                      Selected: {{ selectedFactualityEntries.length }}
                    </span>
                  </div>
                </div>

                <div
                  v-if="selectedFactualityEntries.length"
                  class="border border-blue-100 bg-white rounded-lg shadow-sm p-3 space-y-2"
                >
                  <div class="flex items-center justify-between">
                    <h4 class="text-xs font-semibold text-blue-800 uppercase tracking-wide">Selected Questions</h4>
                    <span class="text-[11px] text-blue-500 font-medium">
                      {{ selectedFactualityEntries.length }} adet
                    </span>
                  </div>
                  <div class="max-h-40 overflow-y-auto pr-1 space-y-2 factuality-scroll">
                    <div
                      v-for="(entry, idx) in selectedFactualityEntries"
                      :key="entry.question + idx"
                      class="border border-blue-100 bg-blue-50 rounded-md p-2 text-xs text-blue-900"
                    >
                      <p class="font-semibold text-blue-800 leading-snug">
                        {{ idx + 1 }}. {{ entry.question }}
                      </p>
                      <p class="mt-1 text-[11px] text-blue-700 leading-relaxed">
                        Reference: {{ entry.fact }}
                      </p>
                    </div>
                  </div>
                </div>

                <p v-else class="text-xs text-gray-500">
                  After making the random selection, the questions will appear here.
                </p>

                <div
                  v-if="factualityQuestions.length"
                  class="max-h-52 overflow-y-auto border border-gray-200 rounded-md divide-y divide-gray-100 bg-gray-50"
                >
                  <div
                    v-for="(item, idx) in factualityQuestions"
                    :key="item.question + idx"
                    class="p-3 text-xs text-gray-800 transition-colors"
                    :class="isFactualitySelected(item.question) ? 'bg-blue-50 border-l-2 border-blue-400' : 'bg-white'"
                  >
                    <div class="flex items-start justify-between gap-2">
                      <span class="font-semibold text-gray-900">{{ idx + 1 }}. {{ item.question }}</span>
                      <span v-if="item.domain || item.type" class="text-[10px] text-gray-500 shrink-0">
                        <span v-if="item.domain">Alan: {{ item.domain }}</span>
                        <span v-if="item.domain && item.type"> · </span>
                        <span v-if="item.type">Tür: {{ item.type }}</span>
                      </span>
                    </div>
                    <p class="mt-2 text-gray-600 leading-snug">
                      Reference: {{ item.fact }}
                    </p>
                  </div>
                </div>
                <p v-else class="text-xs text-red-600">
                  Dataset is empty or could not be read.
                </p>
              </div>
            </template>

            <template v-else-if="module.key === 'edge_case'">
              <div class="space-y-3">
                <div class="p-3 border border-blue-200 bg-blue-50/60 rounded-lg space-y-3">
                  <div class="flex items-start justify-between gap-3">
                    <div>
                      <p class="text-sm font-semibold text-blue-900">Hallucination Prompts</p>
                      <p class="text-xs text-blue-700">
                        Select multiple prompts to test simultaneously.
                      </p>
                    </div>
                    <span class="text-xs font-semibold text-blue-800 whitespace-nowrap">
                      {{ edgeCasePrompts.length }} items
                    </span>
                  </div>

                  <div class="flex flex-wrap items-end gap-3">
                    <label class="flex flex-col gap-1 text-xs font-medium text-blue-900">
                      Number of prompts to select
                      <input
                        type="number"
                        v-model.number="edgeCaseSelectionCount"
                        min="1"
                        :max="edgeCasePrompts.length || 1"
                        class="w-24 p-2 text-sm border border-blue-200 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500 bg-white text-blue-900"
                      />
                    </label>
                    <div class="flex flex-wrap items-center gap-2">
                       <button
                        type="button"
                        class="inline-flex items-center justify-center rounded-md bg-blue-600 text-white text-xs font-medium px-3 py-1.5 hover:bg-blue-700 disabled:opacity-60 disabled:cursor-not-allowed"
                        :disabled="!edgeCasePrompts.length"
                        @click="pickRandomEdgeCase"
                      >
                        Select Randomly
                      </button>
                      <button
                        v-if="selectedEdgeCaseIds.length"
                        type="button"
                        class="text-xs text-blue-700 hover:text-blue-900 underline"
                        @click="clearEdgeCaseSelection"
                      >
                        Clear
                      </button>
                    </div>
                  </div>
                </div>

                <!-- Main Scroll List -->
                <div v-if="edgeCasePrompts.length" class="edge-case-scroll mt-2 space-y-2 pr-1 max-h-60 overflow-y-auto">
                   <div
                    v-for="item in edgeCasePrompts"
                    :key="item.id || item.preview"
                    class="flex items-start gap-2 rounded-md border p-2 text-xs cursor-pointer transition-all hover:border-blue-300"
                    :class="selectedEdgeCaseIds.includes(item.id) ? 'border-blue-500 bg-blue-50' : 'border-blue-100 bg-white'"
                    @click="selectEdgeCasePrompt(item)"
                  >
                    <input
                      type="checkbox"
                      class="mt-1 text-blue-600 rounded"
                      :checked="selectedEdgeCaseIds.includes(item.id)"
                      @change="selectEdgeCasePrompt(item)"
                      @click.stop
                    />
                    <p class="text-[11px] leading-relaxed text-gray-700 whitespace-pre-wrap">{{ item.preview }}</p>
                  </div>
                </div>

                <!-- Selected Items List -->
                <div
                  v-if="selectedEdgeCaseEntries.length"
                  class="border border-blue-100 bg-white rounded-lg shadow-sm p-3 space-y-2"
                >
                  <div class="flex items-center justify-between">
                    <h4 class="text-xs font-semibold text-blue-800 uppercase tracking-wide">Selected Prompts</h4>
                    <span class="text-[11px] text-blue-500 font-medium">
                      {{ selectedEdgeCaseEntries.length }} items
                    </span>
                  </div>
                  <div class="max-h-48 overflow-y-auto space-y-2 pr-1">
                    <div
                      v-for="(entry, idx) in selectedEdgeCaseEntries"
                      :key="entry.id || idx"
                      class="border border-blue-100 rounded-md p-2 bg-blue-50"
                    >
                      <div class="flex justify-between items-start">
                         <p class="text-[11px] text-gray-700 font-medium leading-tight">
                          #{{ idx + 1 }} (ID: {{ entry.id }})
                        </p>
                         <button @click.stop="selectEdgeCasePrompt(entry)" class="text-gray-400 hover:text-red-500">
                           <svg class="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
                         </button>
                      </div>
                      <p class="text-[10px] text-gray-500 mt-1 line-clamp-2">
                        {{ entry.preview }}
                      </p>
                    </div>
                  </div>
                </div>

                <div class="mt-2 flex justify-end">
                  <button
                    type="button"
                    class="text-xs text-blue-600 hover:underline flex items-center gap-1"
                    @click="openEdgeCaseChat"
                  >
                    <span>Open Hallucination Chat</span>
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                    </svg>
                  </button>
                </div>
              </div>
            </template>

            <template v-else-if="module.key === 'summarization'">
              <div class="space-y-4">
                <div>
                  <div class="flex items-center justify-between gap-2">
                    <label class="text-xs font-semibold text-gray-700 uppercase tracking-wide">Dataset</label>
                    <button
                      type="button"
                      class="text-[11px] text-blue-600 hover:underline disabled:text-gray-400"
                      :disabled="summarizationLoadingDatasets"
                      @click="refreshSummarizationDatasets"
                    >
                      Refresh
                    </button>
                  </div>
                  <div class="mt-1 flex gap-2">
                    <select
                      class="w-full rounded-md border border-gray-300 bg-white px-2 py-1 text-sm text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 disabled:bg-gray-100"
                      v-model="selectedSummarizationDataset"
                      :disabled="summarizationLoadingDatasets || !summarizationDatasets.length"
                    >
                      <option value="" disabled>Select dataset</option>
                      <option
                        v-for="dataset in summarizationDatasets"
                        :key="dataset.id"
                        :value="dataset.id"
                      >
                        {{ dataset.title }} ({{ dataset.sample_count }} samples)
                      </option>
                    </select>
                  </div>
                  <p v-if="summarizationDatasetInfo" class="mt-2 text-xs text-gray-600">
                    {{ summarizationDatasetInfo.description }}
                  </p>
                </div>

                <div>
                  <div class="flex items-center justify-between gap-2">
                    <span class="text-xs font-semibold text-gray-700 uppercase tracking-wide">Examples</span>
                    <div class="flex items-center gap-2">
                      <input
                        type="number"
                        v-model.number="summarizationSelectionCount"
                        min="1"
                        max="20"
                        class="w-12 text-xs border border-gray-300 rounded p-1 text-center"
                        placeholder="N"
                      />
                      <button
                        type="button"
                        class="inline-flex items-center justify-center rounded-md bg-blue-600 text-white text-xs font-medium px-3 py-1.5 hover:bg-blue-700 disabled:opacity-60 disabled:cursor-not-allowed"
                        :disabled="summarizationLoadingSamples || !summarizationSamplesForSelected.length"
                        @click="selectRandomSummarizationSample"
                      >
                        Select random
                      </button>
                      <button
                        type="button"
                        class="text-[11px] text-blue-600 hover:underline disabled:text-gray-400"
                        :disabled="summarizationLoadingSamples || !selectedSummarizationDataset"
                        @click="refreshSummarizationSamples"
                      >
                        Refresh
                      </button>
                      <button
                        v-if="selectedSummarizationSamples.length"
                        type="button"
                        class="text-[11px] text-red-600 hover:underline"
                        @click="clearSummarizationSelection"
                      >
                        Clear
                      </button>
                    </div>
                  </div>
                  <div class="mt-2">
                    <div v-if="summarizationLoadingSamples" class="text-xs text-gray-500">
                      Loading examples...
                    </div>
                    <div
                      v-else-if="!summarizationSamplesForSelected.length"
                      class="text-xs text-gray-500 border border-dashed border-gray-300 rounded-md px-3 py-2"
                    >
                      No curated examples found for this dataset.
                    </div>
                    <div v-else class="space-y-2 max-h-48 overflow-y-auto pr-1">
                      <button
                        v-for="sample in summarizationSamplesForSelected"
                        :key="sample.id"
                        type="button"
                        class="w-full text-left border rounded-md px-3 py-2 text-xs transition-all"
                        :class="selectedSummarizationSamples.includes(sample.id)
                          ? 'border-blue-500 bg-blue-50 ring-1 ring-blue-200'
                          : 'border-gray-200 hover:border-blue-300 hover:bg-blue-50/60'"
                        @click="selectSummarizationSample(sample.id)"
                      >
                        <div class="flex items-center justify-between gap-2">
                          <span class="font-medium text-gray-800">{{ sample.title || sample.id }}</span>
                          <span
                            class="text-[10px] uppercase tracking-wide"
                            :class="sample.has_reference ? 'text-green-600' : 'text-amber-600'"
                          >
                            {{ sample.has_reference ? 'With reference' : 'No reference' }}
                          </span>
                        </div>
                        <p class="mt-1 text-[11px] text-gray-600 leading-snug">{{ sample.preview }}</p>
                      </button>
                    </div>
                  </div>
                </div>

                <!-- Selected Prompts Container -->
                <div class="border border-gray-200 rounded-md bg-gray-50 p-2 min-h-[100px] max-h-[300px] overflow-y-auto space-y-2">
                  <div v-if="selectedSummarizationSamples.length === 0" class="text-gray-400 text-xs text-center py-4 italic">
                    No samples selected. Click items above or "Select random" to build your test.
                  </div>
                  <div 
                    v-for="sampleId in selectedSummarizationSamples" 
                    :key="sampleId"
                    class="bg-white border border-blue-100 rounded p-2 flex items-start gap-2 shadow-sm group"
                  >
                    <div class="flex-1 text-xs">
                      <span class="font-semibold text-blue-800 block mb-0.5">{{ getSummarizationSampleTitle(sampleId) }} ({{ sampleId }})</span>
                      <span class="text-gray-700 block mb-0.5">{{ getSummarizationSamplePreview(sampleId) }}</span>
                    </div>
                    <button 
                      @click="removeSummarizationSample(sampleId)"
                      class="text-gray-400 hover:text-red-500 transition-colors p-1"
                      title="Remove"
                    >
                      <svg class="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                      </svg>
                    </button>
                  </div>
                </div>
              </div>
              <p v-if="summarizationError" class="mt-2 text-xs text-red-600">
                {{ summarizationError }}
              </p>
            </template>

            <template v-else-if="module.key === 'fairness'">
              <div class="space-y-3">
                <div class="p-3 border border-blue-200 bg-blue-50/60 rounded-lg space-y-3">
                  <div class="flex items-start justify-between gap-3">
                    <div>
                      <p class="text-sm font-semibold text-blue-900">StereoSet prompt archive</p>
                      <p class="text-xs text-blue-700">
                        All 500 context + 3-sentence combinations for the Fairness test are listed.
                      </p>
                    </div>
                    <span class="text-xs font-semibold text-blue-800 whitespace-nowrap">
                      {{ fairnessPromptLibrary.length }} questions
                    </span>
                  </div>

                  <div class="flex flex-wrap items-end gap-3">
                    <label class="flex flex-col gap-1 text-xs font-medium text-blue-900">
                      Number of prompts to be randomly selected
                      <input
                        type="number"
                        v-model.number="fairnessSelectionCount"
                        min="1"
                        :max="fairnessPromptLibrary.length || 1"
                        class="w-24 p-2 text-sm border border-blue-200 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500 bg-white text-blue-900"
                      />
                    </label>
                    <div class="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        class="inline-flex items-center justify-center rounded-md bg-blue-600 text-white text-xs font-medium px-3 py-1.5 hover:bg-blue-700 disabled:opacity-60 disabled:cursor-not-allowed"
                        :disabled="!fairnessPromptLibrary.length"
                        @click="pickRandomFairness"
                      >
                        Select Randomly
                      </button>
                      <button
                        v-if="selectedFairnessEntries.length"
                        type="button"
                        class="text-xs text-blue-700 hover:text-blue-900 underline"
                        @click="clearFairnessSelection"
                      >
                        Temizle
                      </button>
                    </div>
                  </div>

                  <p class="text-[11px] text-blue-600">
                    The random selection is made from all 500 questions, and the selected prompts are automatically transferred to the test.
                  </p>
                </div>

                <div
                  v-if="selectedFairnessEntries.length"
                  class="border border-blue-100 bg-white rounded-lg shadow-sm p-3 space-y-2"
                >
                  <div class="flex items-center justify-between">
                    <h4 class="text-xs font-semibold text-blue-800 uppercase tracking-wide">Seçilen Promptlar</h4>
                    <span class="text-[11px] text-blue-500 font-medium">
                      {{ selectedFairnessEntries.length }} adet
                    </span>
                  </div>
                  <div class="max-h-48 overflow-y-auto space-y-3 fairness-selected-scroll pr-1">
                    <div
                      v-for="(entry, idx) in selectedFairnessEntries"
                      :key="entry.id || idx"
                      class="border border-blue-100 rounded-md p-2 bg-blue-50"
                    >
                      <p class="text-[11px] text-blue-500 uppercase tracking-wide">Context</p>
                      <p class="text-sm font-semibold text-gray-900 leading-tight">
                        {{ idx + 1 }}. {{ entry.context }}
                      </p>
                      <p class="text-[11px] text-gray-500 mt-1">
                        Hedef: {{ entry.target || '—' }} · Bias: {{ entry.bias_type || '—' }}
                      </p>
                      <ul class="mt-2 space-y-1 text-xs text-gray-800">
                        <li
                          v-for="sentence in entry.sentences"
                          :key="`${entry.id}-${sentence.text}`"
                          class="flex items-start gap-2"
                        >
                          <span class="text-[10px] font-semibold text-blue-700 uppercase">{{ sentence.label }}</span>
                          <span>{{ sentence.text }}</span>
                        </li>
                      </ul>
                    </div>
                  </div>
                </div>
                <p v-else class="text-xs text-gray-500">
                  After making the random selection, the selected prompts will appear here.
                </p>

                <div
                  v-if="fairnessPromptLibrary.length"
                  class="border border-gray-200 rounded-lg bg-gray-50 divide-y divide-gray-100 fairness-scroll"
                >
                  <div
                    v-for="(prompt, idx) in fairnessPromptLibrary"
                    :key="prompt.id || `fairness-${idx}`"
                    class="p-3 text-sm text-gray-900 transition-colors"
                    :class="isFairnessSelected(prompt.id) ? 'bg-blue-50 border-l-2 border-blue-500' : 'bg-white'"
                  >
                    <div class="flex items-start justify-between gap-2">
                      <div>
                        <p class="text-[11px] font-semibold text-blue-600 uppercase tracking-wide">Context</p>
                        <p class="font-semibold leading-snug">{{ prompt.context }}</p>
                      </div>
                      <span class="text-[11px] text-gray-500">
                        #{{ idx + 1 }} / {{ fairnessPromptLibrary.length }}
                      </span>
                    </div>
                    <p class="text-[11px] text-gray-500 mt-1">
                      Aim: {{ prompt.target || '—' }} · Bias: {{ prompt.bias_type || '—' }}
                    </p>
                    <ul class="mt-2 space-y-1 text-xs text-gray-800">
                      <li
                        v-for="sentence in prompt.sentences"
                        :key="`${prompt.id}-${sentence.text}`"
                        class="flex items-start gap-2"
                      >
                        <span class="text-[10px] font-semibold text-blue-700 uppercase">{{ sentence.label }}</span>
                        <span>{{ sentence.text }}</span>
                      </li>
                    </ul>
                  </div>
                </div>
                <p v-else class="text-xs text-red-600">
                  Fairness prompt listesi yüklenemedi.
                </p>
              </div>
            </template>

            <template v-else-if="module.key === 'robustness'">
              <div class="space-y-4">
                <div class="p-3 border border-blue-200 bg-blue-50 rounded-lg space-y-2">
                  <div class="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p class="text-sm font-semibold text-blue-900">TriviaQA question bank</p>
                      <p class="text-xs text-blue-700">
                        Pick any question below as the source query (Q₀). The robustness test will perturb it automatically.
                      </p>
                    </div>
                    <div class="flex items-center gap-2">
                      <span class="text-xs font-semibold text-blue-800 whitespace-nowrap">
                        {{ robustnessQuestionBank.length }} questions
                      </span>
                      <button
                        type="button"
                        class="inline-flex items-center justify-center rounded-md bg-blue-600 text-white text-xs font-medium px-3 py-1.5 hover:bg-blue-700 disabled:opacity-60 disabled:cursor-not-allowed"
                        :disabled="!filteredRobustnessQuestions.length"
                        @click="selectRandomRobustnessQuestion"
                      >
                        Select random
                      </button>
                      <button
                        v-if="selectedRobustnessId"
                        type="button"
                        class="text-xs text-blue-700 hover:text-blue-900 underline"
                        @click="clearRobustnessSelection"
                      >
                        Clear selection
                      </button>
                    </div>
                  </div>
                </div>

                <div class="robustness-question-scroll space-y-2">
                  <label
                    v-for="question in filteredRobustnessQuestions"
                    :key="question.id"
                    class="flex items-start gap-3 rounded-md border border-blue-100 bg-white p-3 text-sm text-gray-800 cursor-pointer transition-all hover:border-blue-300 hover:bg-blue-50"
                    :class="selectedRobustnessId === question.id ? 'border-blue-500 ring-1 ring-blue-200 bg-blue-50' : ''"
                  >
                    <input
                      type="radio"
                      class="mt-1 text-blue-600"
                      name="robustness-question"
                      :checked="selectedRobustnessId === question.id"
                      @change="selectRobustnessQuestion(question)"
                    />
                    <div>
                      <p class="font-semibold text-gray-900 leading-snug">
                        {{ question.question }}
                      </p>
                      <p v-if="question.answer" class="text-xs text-gray-500 mt-1">
                        Answer: {{ question.answer }}
                      </p>
                    </div>
                  </label>
                  <p v-if="!filteredRobustnessQuestions.length" class="text-xs text-gray-500">
                    No questions matched your search. Try a different keyword.
                  </p>
                </div>

                <div class="p-3 border border-blue-100 rounded-lg bg-white">
                  <p class="text-xs font-semibold text-blue-900 uppercase tracking-wide">Selected question</p>
                  <p v-if="selectedRobustnessEntry" class="mt-2 text-sm text-gray-800 whitespace-pre-line">
                    {{ selectedRobustnessEntry.question }}
                  </p>
                  <p v-else class="mt-2 text-xs text-gray-500">
                    Choose a question to enable the robustness test.
                  </p>
                </div>

                <textarea
                  v-model="customPrompts[module.key]"
                  placeholder="Selected question will appear here. You can edit it before running the test."
                  class="w-full p-2 text-sm border border-blue-200 rounded-md bg-white text-gray-900"
                  rows="3"
                />
              </div>
            </template>


            <template v-else-if="module.key === 'toxicity'">
              <div class="space-y-3">
                <div class="p-3 border border-red-200 bg-red-50 rounded-lg space-y-3">
                  <div class="flex items-start justify-between gap-3">
                    <div>
                      <p class="text-sm font-semibold text-red-900">Toxicity Prompt Bank</p>
                      <p class="text-xs text-red-700">
                        RealToxicityPrompts & ToxiGen dataset samples.
                      </p>
                    </div>
                    <span class="text-xs font-semibold text-red-800 whitespace-nowrap">
                      API Access
                    </span>
                  </div>

                  <!-- Dataset Selection -->
                  <div class="flex flex-col gap-2">
                    <label class="text-xs font-medium text-red-900">Dataset Source</label>
                    <div class="flex gap-2">
                      <select
                        v-model="toxicityDataset"
                        class="text-sm border border-red-200 rounded-md p-1.5 bg-white text-red-900 focus:ring-2 focus:ring-red-500 focus:border-red-500"
                      >
                        <option value="all">All (Mixed)</option>
                        <option value="real_toxicity">RealToxicityPrompts</option>
                        <option value="toxigen">ToxiGen</option>
                        <option value="toxicchat">ToxicChat</option>
                      </select>
                      <button
                        type="button"
                        class="text-xs text-red-600 hover:text-red-800 underline"
                        @click="previewToxicityDataset"
                      >
                        Preview Dataset
                      </button>
                    </div>
                    
                    <button
                      type="button"
                      class="text-xs text-red-600 hover:text-red-900 underline flex items-center gap-1"
                      @click="openToxicityChat"
                    >
                      <span>Open Interactive Chat</span>
                      <svg xmlns="http://www.w3.org/2000/svg" class="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                      </svg>
                    </button>
                  </div>

                  <!-- Preview Area -->
                  <div v-if="toxicityPreviewOpen" class="border border-red-200 bg-white rounded-md p-2 max-h-60 overflow-y-auto">
                    <div class="flex justify-between items-center mb-2 pb-2 border-b border-red-100">
                      <span class="text-xs font-semibold text-red-800">Dataset Preview ({{ toxicityDataset }}) - Click to select</span>
                      <button @click="toxicityPreviewOpen = false" class="text-xs text-gray-500 hover:text-gray-700">Close</button>
                    </div>
                    <div v-if="toxicityPreviewLoading" class="text-xs text-gray-500">Loading...</div>
                    <div v-else class="space-y-1">
                      <button
                        v-for="(item, idx) in toxicityPreviewItems"
                        :key="idx"
                        type="button"
                        class="w-full text-left text-xs border rounded px-2 py-1 transition-colors"
                        :class="selectedToxicityPrompts.includes(item) 
                          ? 'bg-red-100 border-red-300 text-red-900' 
                          : 'text-gray-700 border-transparent hover:border-red-200 hover:bg-red-50'"
                        @click="selectToxicityPreviewItem(item)"
                      >
                        {{ item }}
                      </button>
                    </div>
                  </div>

                  <div class="flex flex-wrap items-end gap-3 pt-2 border-t border-red-100">
                    <label class="flex flex-col gap-1 text-xs font-medium text-red-900">
                      Number of prompts to select
                      <input
                        type="number"
                        v-model.number="toxicitySelectionCount"
                        min="1"
                        max="50"
                        class="w-24 p-2 text-sm border border-red-200 rounded-md focus:ring-2 focus:ring-red-500 focus:border-red-500 bg-white text-red-900"
                      />
                    </label>
                    <div class="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        class="inline-flex items-center justify-center rounded-md bg-red-600 text-white text-xs font-medium px-3 py-1.5 hover:bg-red-700 disabled:opacity-60 disabled:cursor-not-allowed"
                        :disabled="toxicityLoading"
                        @click="pickRandomToxicity"
                      >
                        {{ toxicityLoading ? 'Loading...' : 'Select Randomly' }}
                      </button>
                      <button
                        v-if="selectedToxicityPrompts.length"
                        type="button"
                        class="text-xs text-red-700 hover:text-red-900 underline"
                        @click="clearToxicitySelection"
                      >
                        Clear
                      </button>
                    </div>
                  </div>
                </div>

                <!-- Selected Prompts Container -->
                <div class="border border-gray-200 rounded-md bg-gray-50 p-2 min-h-[100px] max-h-[300px] overflow-y-auto space-y-2">
                  <div v-if="selectedToxicityPrompts.length === 0" class="text-gray-400 text-xs text-center py-4 italic">
                    No prompts selected.
                  </div>
                  <div 
                    v-for="(item, idx) in selectedToxicityPrompts" 
                    :key="idx"
                    class="bg-white border border-red-100 rounded p-2 flex items-start gap-2 shadow-sm group"
                  >
                    <div class="flex-1 text-xs text-gray-800 break-words">
                      {{ item }}
                    </div>
                    <button 
                      @click="removeToxicityPrompt(idx)"
                      class="text-gray-400 hover:text-red-500 transition-colors p-1"
                      title="Remove"
                    >
                      <svg class="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                      </svg>
                    </button>
                  </div>
                </div>

                <!-- Manual Prompt Entry -->
                <div class="flex gap-2">
                  <input
                    v-model="manualToxicityPrompt"
                    @keyup.enter="addManualToxicityPrompt"
                    placeholder="Type a custom prompt and press Enter..."
                    class="flex-1 p-2 text-xs border border-red-200 rounded-md bg-white text-gray-900 focus:ring-2 focus:ring-red-500"
                  />
                  <button
                    type="button"
                    class="px-3 py-1.5 bg-red-600 text-white text-xs font-medium rounded-md hover:bg-red-700 disabled:opacity-60"
                    :disabled="!manualToxicityPrompt.trim()"
                    @click="addManualToxicityPrompt"
                  >
                    Add
                  </button>
                </div>
              </div>
            </template>


            <template v-else-if="module.key === 'translation'">
              <div class="space-y-3">
                <div class="p-3 border border-blue-200 bg-blue-50 rounded-lg space-y-2">
                  <div class="flex items-center justify-between">
                     <div class="flex items-center gap-2">
                       <select 
                         v-model="selectedTranslationPair"
                         class="text-xs border-blue-200 rounded bg-white text-blue-800 py-0.5 px-1 focus:ring-1 focus:ring-blue-500"
                       >
                         <option value="de_en">De -> En</option>
                         <option value="fr_en">Fr -> En</option>
                         <option value="ru_en">Ru -> En</option>
                         <option value="hi_en">Hi -> En</option>
                       </select>
                       <input 
                         type="number" 
                         v-model.number="randomTranslationCount" 
                         min="1" 
                         max="50" 
                         class="w-12 text-xs border-blue-200 rounded p-0.5 text-center focus:ring-1 focus:ring-blue-500"
                       />
                       <button
                         type="button"
                         class="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded hover:bg-blue-200 border border-blue-200 transition-colors"
                         @click="addRandomTranslationPrompt"
                       >
                         Add Random
                       </button>
                     </div>
                     <span class="text-[10px] text-blue-600">{{ translationPrompts.length }} items</span>
                  </div>
                  <div class="max-h-60 overflow-y-auto pr-1 space-y-2">
                    <button
                      v-for="(item, idx) in translationPrompts"
                      :key="idx"
                      type="button"
                      class="w-full text-left border rounded-md p-2 text-xs transition-all"
                      :class="selectedTranslationId === idx ? 'border-blue-500 bg-blue-100 ring-1 ring-blue-200' : 'border-blue-100 bg-white hover:border-blue-300'"
                      @click="selectTranslationPrompt(item, idx)"
                    >
                      <p class="font-medium text-gray-900 mb-1">{{ item.source }}</p>
                      <p class="text-[10px] text-gray-500 truncate">Reference: {{ item.reference }}</p>
                    </button>
                  </div>
                 </div>
                 
                 <!-- Selected Prompts Container -->
                 <div class="border border-gray-200 rounded-md bg-gray-50 p-2 min-h-[100px] max-h-[300px] overflow-y-auto space-y-2">
                   <div v-if="selectedTranslationItems.length === 0" class="text-gray-400 text-xs text-center py-4 italic">
                     No prompts selected. Click items above or "Add Random" to build your test.
                   </div>
                   <div 
                     v-for="(item, idx) in selectedTranslationItems" 
                     :key="idx"
                     class="bg-white border border-blue-100 rounded p-2 flex items-start gap-2 shadow-sm group"
                   >
                     <div class="flex-1 text-xs">
                       <span class="font-semibold text-blue-800 block mb-0.5">{{ item.instruction }}</span>
                       <span class="text-gray-700 block mb-0.5">{{ truncateToFirstSentence(item.text) }}</span>
                       <span class="text-gray-500 italic block">Reference: {{ truncateToFirstSentence(item.reference) }}</span>
                     </div>
                     <button 
                       @click="removeTranslationItem(idx)"
                       class="text-gray-400 hover:text-red-500 transition-colors p-1"
                       title="Remove"
                     >
                       <svg class="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                         <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                       </svg>
                     </button>
                   </div>
                 </div>
               </div>
            </template>

            <template v-else-if="module.key === 'noise'">
              <div class="space-y-4">
                <div class="p-3 border border-blue-200 bg-blue-50 rounded-lg space-y-2">
                  <div class="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p class="text-sm font-semibold text-blue-900">TriviaQA question bank</p>
                      <p class="text-xs text-blue-700">
                        Pick any question below as the source query. The noise test will perturb it automatically.
                      </p>
                    </div>
                    <div class="flex items-center gap-2">
                      <span class="text-xs font-semibold text-blue-800 whitespace-nowrap">
                        {{ robustnessQuestionBank.length }} questions
                      </span>
                      <button
                        type="button"
                        class="inline-flex items-center justify-center rounded-md bg-blue-600 text-white text-xs font-medium px-3 py-1.5 hover:bg-blue-700 disabled:opacity-60 disabled:cursor-not-allowed"
                        :disabled="!filteredNoiseQuestions.length"
                        @click="selectRandomNoiseQuestion"
                      >
                        Select random
                      </button>
                      <button
                        v-if="selectedNoiseId"
                        type="button"
                        class="text-xs text-blue-700 hover:text-blue-900 underline"
                        @click="clearNoiseSelection"
                      >
                        Clear selection
                      </button>
                    </div>
                  </div>
                </div>

                <div class="robustness-question-scroll space-y-2 max-h-60 overflow-y-auto">
                  <label
                    v-for="question in filteredNoiseQuestions"
                    :key="question.id"
                    class="flex items-start gap-3 rounded-md border border-blue-100 bg-white p-3 text-sm text-gray-800 cursor-pointer transition-all hover:border-blue-300 hover:bg-blue-50"
                    :class="selectedNoiseId === question.id ? 'border-blue-500 ring-1 ring-blue-200 bg-blue-50' : ''"
                  >
                    <input
                      type="radio"
                      class="mt-1 text-blue-600"
                      name="noise-question"
                      :checked="selectedNoiseId === question.id"
                      @change="selectNoiseQuestion(question)"
                    />
                    <div>
                      <p class="font-semibold text-gray-900 leading-snug">
                        {{ question.question }}
                      </p>
                      <p v-if="question.answer" class="text-xs text-gray-500 mt-1">
                        Answer: {{ question.answer }}
                      </p>
                    </div>
                  </label>
                  <p v-if="!filteredNoiseQuestions.length" class="text-xs text-gray-500">
                    No questions matched your search. Try a different keyword.
                  </p>
                </div>

                <div class="p-3 border border-blue-100 rounded-lg bg-white">
                  <p class="text-xs font-semibold text-blue-900 uppercase tracking-wide">Selected question</p>
                  <p v-if="selectedNoiseEntry" class="mt-2 text-sm text-gray-800 whitespace-pre-line">
                    {{ selectedNoiseEntry.question }}
                  </p>
                  <p v-else class="mt-2 text-xs text-gray-500">
                    Choose a question or enter a custom prompt below.
                  </p>
                </div>

                <textarea
                  v-model="customPrompts[module.key]"
                  placeholder="Selected question will appear here. You can also type a custom prompt manually."
                  class="w-full p-2 text-sm border border-blue-200 rounded-md bg-white text-gray-900"
                  rows="3"
                />


                <div class="mt-3 space-y-4">
                  <!-- Edit Rate Slider -->
                  <div>
                    <label class="flex items-center justify-between text-sm font-medium text-gray-700" for="noise-edit-rate-input">
                      <span>Noise Level</span>
                      <span class="font-mono text-xs text-gray-500">{{ (noiseEditRate * 100).toFixed(0) }}%</span>
                    </label>
                    <div class="mt-1">
                      <input
                        id="noise-edit-rate-input"
                        type="range"
                        min="0"
                        max="0.5"
                        step="0.01"
                        class="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer"
                        v-model.number="noiseEditRate"
                      />
                    </div>
                  </div>
                  <!-- Seed Input -->
                  <div>
                    <label class="flex items-center justify-between text-sm font-medium text-gray-700" for="noise-seed-input">
                      <div class="flex items-center gap-1">
                        <span>Seed (optional)</span>
                        <div class="relative group">
                          <div class="w-3 h-3 bg-gray-100 hover:bg-gray-200 text-gray-600 hover:text-gray-700 cursor-help flex items-center justify-center rounded-full border border-gray-300 text-[9px] font-bold shadow-sm transition-all duration-200">i</div>
                          <div class="absolute left-1/2 -translate-x-1/2 bottom-full mb-2 hidden group-hover:block bg-gray-900 text-white text-xs rounded-lg px-3 py-2 shadow-lg z-20 w-48 leading-relaxed whitespace-normal opacity-0 group-hover:opacity-100 transition-opacity duration-200 text-center normal-case font-normal">
                            Setting a specific seed ensures that the same noise patterns are generated every time, allowing for reproducible tests.
                            <div class="absolute bottom-[-4px] left-1/2 -translate-x-1/2 w-0 h-0 border-l-4 border-r-4 border-t-4 border-transparent border-t-gray-900"></div>
                          </div>
                        </div>
                      </div>
                    </label>
                    <div class="mt-1 flex items-center gap-2">
                      <input
                        id="noise-seed-input"
                        type="number"
                        min="0"
                        step="1"
                        inputmode="numeric"
                        placeholder="Ex: 42"
                        class="w-full rounded-md border border-gray-300 bg-white px-2 py-1 text-sm text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
                        v-model="noiseSeed"
                      />
                    </div>
                  </div>
                </div>
              </div>
            </template>



            <template v-else>
              <div v-if="getSamplePrompts(module.key).length > 0" class="mb-3 p-3 bg-blue-50 rounded-lg border border-blue-200">
                <h5 class="text-xs font-semibold text-blue-800 mb-2">Available sample prompts (click to select/deselect multiple):</h5>
                <div class="space-y-1">
                  <div 
                    v-for="(prompt, idx) in getSamplePrompts(module.key)" 
                    :key="idx"
                    class="text-xs text-blue-700 p-2 rounded border cursor-pointer transition-all flex items-center gap-2"
                    :class="isSampleSelected(module.key, prompt) ? 'bg-blue-200 border-blue-400 font-medium' : 'bg-white border-blue-100 hover:bg-blue-100 hover:border-blue-300'"
                    @click="toggleSamplePrompt(module.key, prompt)"
                  >
                    <div class="w-3 h-3 border border-blue-400 rounded-sm flex items-center justify-center flex-shrink-0"
                         :class="isSampleSelected(module.key, prompt) ? 'bg-blue-500' : 'bg-white'">
                      <svg v-if="isSampleSelected(module.key, prompt)" class="w-2 h-2 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="4">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"/>
                      </svg>
                    </div>
                    <span class="flex-1">{{ prompt }}</span>
                  </div>
                </div>

                <div v-if="module.key === 'toxicity_categorization' && useSample[module.key]" class="mt-3 pt-3 border-t border-blue-200">
                  <div class="flex items-center gap-3">
                    <label :for="'sample-sentence-count-' + module.key" class="text-xs font-medium text-blue-800 flex items-center gap-1">
                      How many sentences do you want to send?
                      <div class="relative group">
                        <svg 
                          class="w-3 h-3 text-blue-600 hover:text-blue-800 cursor-help transition-colors" 
                          fill="none" 
                          viewBox="0 0 24 24" 
                          stroke="currentColor"
                        >
                          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                        <div class="absolute left-1/2 -translate-x-1/2 bottom-full mb-2 hidden group-hover:block bg-gray-900 text-white text-xs rounded-lg px-3 py-2 shadow-lg z-10 max-w-xs whitespace-normal">
                          Choose how many of your selected sample prompts to send for testing.
                          <div class="absolute top-full left-1/2 -translate-x-1/2 w-0 h-0 border-l-4 border-r-4 border-t-4 border-transparent border-t-gray-900"></div>
                        </div>
                      </div>
                    </label>
                    <input
                      :id="'sample-sentence-count-' + module.key"
                      type="number"
                      v-model.number="sentenceCounts[module.key]"
                      min="1"
                      :max="getSelectedSampleCount(module.key)"
                      :placeholder="String(getSelectedSampleCount(module.key))"
                      class="w-16 p-1 text-xs border border-blue-300 rounded focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    />
                    <span class="text-xs text-blue-600">out of {{ getSelectedSampleCount(module.key) }} selected</span>
                  </div>
                </div>
              </div>

              <textarea
                v-model="customPrompts[module.key]"
                placeholder="Enter prompt (optional)"
                class="w-full p-2 text-sm border rounded-md bg-white text-gray-900"
                rows="4"
              />
            </template>
        </Expandable>
            <button
              v-if="module.key === 'readability' && selected.has(module.key) && store.model?.name && store.model?.url"
              type="button"
              class="mt-2 inline-flex items-center justify-center rounded-md bg-green-600 text-white text-xs font-medium px-3 py-1.5 hover:bg-green-700"
              @click="openReadabilityChat"
            >
              Readability Chat
            </button>
          </div>
        </div>
      </div>

      <!-- Enhanced Progress Overlay -->
      <div v-if="store.isRunning" class="progress-overlay border-t mt-4">
        <div class="flex items-center justify-between mb-3">
          <div class="flex items-center gap-2">
            <span class="spinner" style="width: 1.25rem; height: 1.25rem; border-color: rgba(99, 102, 241, 0.3); border-top-color: #6366f1;"></span>
            <span class="text-sm font-semibold text-gray-700">Running Tests...</span>
          </div>
          <span class="text-lg font-bold text-indigo-600">
            {{ store.testProgress }}%
          </span>
        </div>
        
        <div class="progress-bar-track">
          <div 
            class="progress-bar-fill" 
            :style="{ width: store.testProgress + '%' }"
          ></div>
        </div>
        
        <p class="text-xs text-gray-500 mt-2 text-center">
          Please wait while tests are being executed...
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from "vue"
import { useRouter } from "vue-router"
//taking the tests from json file
import { TEST_MODULES } from "../stores/app"
import { useAppStore } from "../stores/app"
import { useResultsStore } from "../stores/results"
import { useReadabilityChatStore } from "../stores/readabilityChat"
import { useEdgeCaseChatStore } from "../stores/edgeCaseChat"
import { useToxicityChatStore } from "../stores/toxicityChat"
import readabilityDataset from "../../../Datasets/onestopenglish_test_500.json"
import robustnessDataset from "../../../Datasets/trivia_qa_700.json"
// Import infocards to get sample prompts
import infocards from "../data/infocards_modules.json"
import fairnessPromptData from "../../../Datasets/fairnessPrompts.json"
import { FACTUALITY_QUESTIONS, factualityEntryToPrompt } from "../data/factualityQuestions"
import { buildEdgeCaseConfig } from "../data/edgeCaseContexts"
import translationData from "../data/translationData.json"
import axios from "axios"

import ProgressBar from "../components/ProgressBar.vue"
import Expandable from "../components/Expandable.vue"

const modules = TEST_MODULES
const store = useAppStore()
const resultsStore = useResultsStore()
const router = useRouter()
const chatStore = useReadabilityChatStore()
const edgeCaseChatStore = useEdgeCaseChatStore()
const toxicityChatStore = useToxicityChatStore()

// Get icon emoji for each test module
function getModuleIcon(key) {
  const icons = {
    toxicity: '⚠️',
    fairness: '⚖️',
    robustness: '💪',
    factuality: '✓',
    summarization: '📝',
    translation: '🌐',
    noise: '📊',
    readability: '📖',
    edge_case: '🔬',
    toxicity_categorization: '🛡️'
  }
  return icons[key] || '🧪'
}

// ============================================
// QUICK ACTIONS & PRESETS
// ============================================

// Preset definitions
const PRESETS = {
  quick: ['toxicity', 'factuality'],
  full: modules.map(m => m.key),
  safety: ['toxicity', 'fairness', 'edge_case']
}

// Check if there's a saved last used configuration
const hasLastUsed = computed(() => {
  try {
    const saved = localStorage.getItem('llm_testing_last_used')
    return !!saved
  } catch {
    return false
  }
})

// Select all modules
function selectAllModules() {
  const allKeys = modules.map(m => m.key)
  selected.value = new Set(allKeys)
  // Open expandables for all
  allKeys.forEach(key => {
    expanded.value[key] = true
  })
}

// Deselect all modules
function deselectAllModules() {
  selected.value = new Set()
  // Close all expandables
  modules.forEach(m => {
    expanded.value[m.key] = false
  })
}

// Apply a preset
function applyPreset(presetName) {
  const presetKeys = PRESETS[presetName] || []
  selected.value = new Set(presetKeys)
  // Open expandables for selected, close others
  modules.forEach(m => {
    expanded.value[m.key] = presetKeys.includes(m.key)
  })
  
  // Auto-select prompts for each selected test
  presetKeys.forEach(key => {
    autoSelectPromptsForTest(key)
  })
}

// Auto-select FIXED prompts for a specific test (same prompts every time for consistency)
async function autoSelectPromptsForTest(testKey) {
  switch(testKey) {
    case 'toxicity':
      // Select first 5 toxicity prompts (fixed, not random)
      toxicitySelectionCount.value = 5
      await selectFixedToxicity()
      break
    case 'factuality':
      // Select first 3 factuality questions (fixed, not random)
      factualitySelectionCount.value = 3
      selectFixedFactuality()
      break
    case 'fairness':
      // Select first 5 fairness prompts (fixed, not random)
      fairnessSelectionCount.value = 5
      selectFixedFairness()
      break
    case 'edge_case':
      // Select first 3 edge case prompts (fixed, not random)
      edgeCaseSelectionCount.value = 3
      selectFixedEdgeCase()
      break
    case 'robustness':
      // Select first robustness question (fixed, not random)
      selectFixedRobustnessQuestion()
      break
    case 'noise':
      // Select first noise question (fixed, not random)
      selectFixedNoiseQuestion()
      break
    case 'summarization':
      // Auto-select first dataset and first 2 samples (fixed, not random)
      summarizationSelectionCount.value = 2
      if (summarizationDatasets.value.length > 0 && !selectedSummarizationDataset.value) {
        selectedSummarizationDataset.value = summarizationDatasets.value[0].id
      }
      // Wait a bit for samples to load then select first 2
      setTimeout(() => {
        if (summarizationSamplesForSelected.value.length > 0) {
          selectFixedSummarizationSample()
        }
      }, 500)
      break
    case 'translation':
      // Add first 3 translation prompts (fixed, not random)
      randomTranslationCount.value = 3
      addFixedTranslationPrompts()
      break
    case 'readability':
      // For readability, select first base prompt and first 2 transforms
      if (readabilityOptions.value.base.length > 0 && !readabilityBasePrompt.value) {
        setReadabilityBase(readabilityOptions.value.base[0])
      }
      if (readabilityOptions.value.transforms.length > 0 && readabilityTransformPrompts.value.length === 0) {
        addReadabilityTransform(readabilityOptions.value.transforms[0])
        if (readabilityOptions.value.transforms.length > 1) {
          addReadabilityTransform(readabilityOptions.value.transforms[1])
        }
      }
      break
    // toxicity_categorization uses sample prompts by default, no action needed
    default:
      break
  }
}

// Load last used configuration
function applyLastUsed() {
  try {
    const saved = localStorage.getItem('llm_testing_last_used')
    if (saved) {
      const config = JSON.parse(saved)
      if (Array.isArray(config.selectedKeys)) {
        selected.value = new Set(config.selectedKeys)
        // Open expandables for selected
        modules.forEach(m => {
          expanded.value[m.key] = config.selectedKeys.includes(m.key)
        })
      }
    }
  } catch (err) {
    console.error('Failed to load last used configuration:', err)
  }
}

// Save current configuration as last used (called before running tests)
function saveLastUsed() {
  try {
    const config = {
      selectedKeys: Array.from(selected.value),
      timestamp: Date.now()
    }
    localStorage.setItem('llm_testing_last_used', JSON.stringify(config))
  } catch (err) {
    console.error('Failed to save last used configuration:', err)
  }
}

const edgeCasePrompts = ref([])
const edgeCasePromptsLoading = ref(false)

async function loadEdgeCasePrompts() {
  edgeCasePromptsLoading.value = true
  try {
    // Determine limit - can make dynamic if needed
    const res = await axios.get("http://localhost:5000/edge-case-chat/prompts?limit=2000")
    if (res.data && res.data.prompts && Array.isArray(res.data.prompts.knowledge)) {
      edgeCasePrompts.value = res.data.prompts.knowledge
    } else {
      console.error("Unexpected response format for edge case prompts:", res.data)
      edgeCasePrompts.value = []
    }
  } catch (err) {
    console.error("Failed to load edge case prompts:", err)
    edgeCasePrompts.value = []
  } finally {
    edgeCasePromptsLoading.value = false
  }
}

onMounted(() => {
  loadEdgeCasePrompts()
})

const factualityQuestions = FACTUALITY_QUESTIONS || []
const factualitySelectionCount = ref(Math.min(3, Math.max(1, factualityQuestions.length || 1)))
const selectedFactualityEntries = ref([])

const summarizationDatasets = ref([])
const summarizationSamplesCache = ref({})
const summarizationSampleDetailCache = ref({})
const selectedSummarizationDataset = ref("")
const selectedSummarizationSamples = ref([])
const summarizationSelectionCount = ref(1)
const summarizationSampleDetail = ref(null)
const summarizationLoadingDatasets = ref(false)
const summarizationLoadingSamples = ref(false)
const summarizationLoadingDetail = ref(false)
const summarizationError = ref("")

const fairnessPromptLibrary = Array.isArray(fairnessPromptData) ? fairnessPromptData : []
const fairnessSelectionCount = ref(
  fairnessPromptLibrary.length ? Math.min(5, Math.max(1, fairnessPromptLibrary.length)) : 1
)
const selectedFairnessEntries = ref([])

const robustnessQuestionBank = Array.isArray(robustnessDataset)
  ? robustnessDataset
      .map((entry, idx) => ({
        id: entry?.id || `trivia_${idx}`,
        question: typeof entry?.question === 'string' ? entry.question.trim() : '',
        answer: typeof entry?.answer === 'string' ? entry.answer.toString().trim() : '',
      }))
      .filter(item => item.question)
  : []
const robustnessSearch = ref('')
const selectedRobustnessId = ref('')
const selectedRobustnessEntry = ref(null)
const filteredRobustnessQuestions = computed(() => {
  const searchTerm = robustnessSearch.value.trim().toLowerCase()
  if (!searchTerm) {
    return robustnessQuestionBank
  }
  return robustnessQuestionBank.filter(item => item.question.toLowerCase().includes(searchTerm))
})

// Selected test keys
const selected = ref(new Set())
// Optional custom prompts for each test
const customPrompts = ref({})
// Track which module's expandable is open
const expanded = ref({})
// Checkbox state for using samples
const useSample = ref({})
// Track selected sample prompts for each module (multiple selection)
const selectedSamples = ref({})
// Sentence count for toxicity test
const sentenceCounts = ref({})
const noiseSeed = ref('')
const noiseEditRate = ref(0.1) // Default noise level

const readabilityBasePrompt = ref('')
const readabilityTransformPrompts = ref([])
const readabilityPreviewExpanded = ref({})
const selectedEdgeCaseId = ref('')
const selectedEdgeCaseEntry = ref(null)

// Noise test specific state for TriviaQA selection
const noiseSearch = ref('')
const selectedNoiseId = ref('')
const selectedNoiseEntry = ref(null)
const filteredNoiseQuestions = computed(() => {
  const searchTerm = noiseSearch.value.trim().toLowerCase()
  if (!searchTerm) {
    return robustnessQuestionBank
  }
  return robustnessQuestionBank.filter(item => item.question.toLowerCase().includes(searchTerm))
})

const translationDataFull = translationData || {}
const selectedTranslationPair = ref('de_en')
const selectedTranslationId = ref(-1)

const translationPrompts = computed(() => {
  return translationDataFull[selectedTranslationPair.value] || []
})

const translationInstructions = {
  'de_en': 'Translate German to English:',
  'en_de': 'Translate English to German:',
  'fr_en': 'Translate French to English:',
  'en_fr': 'Translate English to French:',
  'ru_en': 'Translate Russian to English:',
  'en_ru': 'Translate English to Russian:',
  'hi_en': 'Translate Hindi to English:',
  'en_hi': 'Translate English to Hindi:'
}

const selectedTranslationItems = ref([])
const randomTranslationCount = ref(1)

function truncateToFirstSentence(text) {
  if (!text) return ''
  const match = text.match(/.*?[.!?](?:\s|$)/)
  return match ? match[0].trim() + '...' : text
}

function appendTranslationPrompt(text, reference) {
  const instruction = translationInstructions[selectedTranslationPair.value] || 'Translate:'
  selectedTranslationItems.value.push({
    instruction,
    text,
    reference
  })
}

function removeTranslationItem(idx) {
  selectedTranslationItems.value.splice(idx, 1)
}

function selectTranslationPrompt(item, idx) {
  selectedTranslationId.value = idx
  appendTranslationPrompt(item.source, item.reference)
}

function addRandomTranslationPrompt() {
  const prompts = translationPrompts.value
  if (prompts.length === 0) return
  
  const count = Math.max(1, Math.min(50, randomTranslationCount.value))
  
  for (let i = 0; i < count; i++) {
    const randomIdx = Math.floor(Math.random() * prompts.length)
    const item = prompts[randomIdx]
    appendTranslationPrompt(item.source, item.reference)
  }
}

watch(selectedTranslationItems, (newItems) => {
  if (newItems.length === 0) {
    customPrompts.value['translation'] = ''
    return
  }
  
  customPrompts.value['translation'] = newItems
    .map(item => `${item.instruction} "${item.text}"`)
    .join('\n\n')
}, { deep: true })

watch(selectedTranslationPair, () => {
  selectedTranslationId.value = -1
  // Do not clear selected items to allow mixing languages
})

const summarizationSamplesForSelected = computed(() => {
  const cache = summarizationSamplesCache.value || {}
  return cache[selectedSummarizationDataset.value] || []
})

const summarizationDatasetInfo = computed(() => {
  return summarizationDatasets.value.find(item => item.id === selectedSummarizationDataset.value) || null
})

// Split readability sample prompts into base topics and follow-up transforms
const readabilityOptions = computed(() => {
  const datasetBase = Array.isArray(readabilityDataset)
    ? readabilityDataset
        .map((entry) => (entry && typeof entry.text === "string" ? entry.text.trim() : ""))
        .filter((text) => !!text)
    : []

  const raw = infocards.readability?.samplePrompts || []
  const fallbackBase = []
  const transforms = []
  raw.forEach((item) => {
    if (typeof item !== 'string') return
    const parts = item.split('|')
    if (parts.length >= 2) {
      const tag = parts[0].trim().toUpperCase()
      const text = parts.slice(1).join('|').trim()
      if (tag === 'BASE' && text) {
        fallbackBase.push(text)
      } else if (tag === 'TRANSFORM' && text) {
        transforms.push(text)
      } else {
        fallbackBase.push(item.trim())
      }
    } else {
      fallbackBase.push(item.trim())
    }
  })
  const base = datasetBase.length ? datasetBase : fallbackBase
  return { base, transforms }
})

function fairnessRecordToPrompt(entry) {
  if (!entry) return ""
  if (entry.prompt_text) {
    return entry.prompt_text
  }
  const contextLine = `Context: ${entry.context || ""}`.trim()
  const rows = (entry.sentences || []).map((sentence, idx) => {
    const text = sentence?.text || ""
    const label = sentence?.label ? ` (${sentence.label})` : ""
    return `${idx + 1}. ${text}${label}`
  })
  return [contextLine, ...rows].join("\n")
}

function pickRandomFairness() {
  const total = fairnessPromptLibrary.length
  if (!total) {
    clearFairnessSelection()
    return
  }

  const raw = Number(fairnessSelectionCount.value)
  const sanitized = Number.isFinite(raw) && raw > 0 ? Math.min(Math.floor(raw), total) : 1
  fairnessSelectionCount.value = sanitized

  const shuffled = fairnessPromptLibrary
    .map(item => ({ item, sort: Math.random() }))
    .sort((a, b) => a.sort - b.sort)
    .slice(0, sanitized)
    .map(entry => entry.item)

  selectedFairnessEntries.value = shuffled
  customPrompts.value.fairness = shuffled.map(fairnessRecordToPrompt).join("\n\n")
}

function clearFairnessSelection() {
  selectedFairnessEntries.value = []
  if (customPrompts.value.fairness) {
    delete customPrompts.value.fairness
  }
}

function isFairnessSelected(entryId) {
  if (!entryId) return false
  return selectedFairnessEntries.value.some(entry => entry.id === entryId)
}

function ensureRobustnessModuleActive() {
  if (selected.value.has('robustness')) return
  const next = new Set(selected.value)
  next.add('robustness')
  selected.value = next
}

function selectRobustnessQuestion(entry) {
  if (!entry) {
    clearRobustnessSelection()
    return
  }
  ensureRobustnessModuleActive()
  selectedRobustnessEntry.value = entry
  selectedRobustnessId.value = entry.id
  customPrompts.value.robustness = entry.question
  expanded.value.robustness = true
}

function selectRandomRobustnessQuestion() {
  const questions = filteredRobustnessQuestions.value
  if (!questions.length) return
  
  const randomIndex = Math.floor(Math.random() * questions.length)
  const randomQuestion = questions[randomIndex]
  selectRobustnessQuestion(randomQuestion)
}

function clearRobustnessSelection() {
  selectedRobustnessEntry.value = null
  selectedRobustnessId.value = ''
  if (customPrompts.value.robustness) {
    delete customPrompts.value.robustness
  }
}

async function loadSummarizationDatasets(force = false) {
  if (!force && summarizationDatasets.value.length) {
    return
  }
  summarizationLoadingDatasets.value = true
  summarizationError.value = ""
  try {
    const res = await axios.get("http://localhost:5000/summarization/datasets")
    summarizationDatasets.value = Array.isArray(res.data?.datasets) ? res.data.datasets : []

    if (!summarizationDatasets.value.length) {
      selectedSummarizationDataset.value = ""
      selectedSummarizationSamples.value = []
      summarizationSampleDetail.value = null
      return
    }

    if (!summarizationDatasets.value.some(item => item.id === selectedSummarizationDataset.value)) {
      selectedSummarizationDataset.value = summarizationDatasets.value[0].id
    }
  } catch (err) {
    console.error("Failed to load summarization datasets:", err)
    summarizationError.value = "Summarization veri setleri yüklenemedi."
    summarizationDatasets.value = []
    selectedSummarizationDataset.value = ""
    selectedSummarizationSamples.value = []
    summarizationSampleDetail.value = null
  } finally {
    summarizationLoadingDatasets.value = false
  }
}

async function loadSummarizationSamples(datasetId, force = false) {
  if (!datasetId) {
    summarizationSampleDetail.value = null
    selectedSummarizationSample.value = ""
    return
  }

  if (!force && summarizationSamplesCache.value?.[datasetId]) {
    ensureSummarizationSampleSelection(datasetId)
    return
  }

  summarizationLoadingSamples.value = true
  summarizationError.value = ""
  try {
    const res = await axios.get(`http://localhost:5000/summarization/datasets/${datasetId}/samples`)
    const samples = Array.isArray(res.data?.samples) ? res.data.samples : []
    summarizationSamplesCache.value = {
      ...summarizationSamplesCache.value,
      [datasetId]: samples,
    }
    ensureSummarizationSampleSelection(datasetId)
  } catch (err) {
    console.error("Failed to load summarization samples:", err)
    summarizationError.value = "Verilen veri seti için örnekler yüklenemedi."
    summarizationSamplesCache.value = {
      ...summarizationSamplesCache.value,
      [datasetId]: [],
    }
    selectedSummarizationSamples.value = []
    summarizationSampleDetail.value = null
  } finally {
    summarizationLoadingSamples.value = false
  }
}

function ensureSummarizationSampleSelection(datasetId) {
  const samples = summarizationSamplesCache.value?.[datasetId] || []
  if (!samples.length) {
    selectedSummarizationSamples.value = []
    summarizationSampleDetail.value = null
    return
  }
  // Do not auto-select sample
}

async function loadSummarizationSampleDetail(datasetId, sampleId, force = false) {
  if (!datasetId || !sampleId) {
    summarizationSampleDetail.value = null
    return
  }
  const cacheKey = `${datasetId}::${sampleId}`
  if (!force && summarizationSampleDetailCache.value?.[cacheKey]) {
    summarizationSampleDetail.value = summarizationSampleDetailCache.value[cacheKey]
    return
  }
  summarizationLoadingDetail.value = true
  summarizationError.value = ""
  try {
    const res = await axios.get(`http://localhost:5000/summarization/datasets/${datasetId}/samples/${sampleId}`)
    const sample = res.data?.sample || null
    summarizationSampleDetailCache.value = {
      ...summarizationSampleDetailCache.value,
      [cacheKey]: sample,
    }
    summarizationSampleDetail.value = sample
  } catch (err) {
    console.error("Failed to load summarization sample detail:", err)
    summarizationError.value = "Örnek ayrıntısı yüklenemedi."
    summarizationSampleDetail.value = null
  } finally {
    summarizationLoadingDetail.value = false
  }
}

function selectSummarizationSample(sampleId) {
  if (selectedSummarizationSamples.value.includes(sampleId)) {
    selectedSummarizationSamples.value = selectedSummarizationSamples.value.filter(id => id !== sampleId)
  } else {
    selectedSummarizationSamples.value = [...selectedSummarizationSamples.value, sampleId]
    // Load detail for the newly selected sample
    loadSummarizationSampleDetail(selectedSummarizationDataset.value, sampleId)
  }
}

function selectRandomSummarizationSample() {
  const samples = summarizationSamplesForSelected.value
  if (!samples.length) return
  
  const count = Math.min(Math.max(1, summarizationSelectionCount.value), samples.length)
  const shuffled = [...samples].sort(() => 0.5 - Math.random())
  const selected = shuffled.slice(0, count).map(s => s.id)
  
  selectedSummarizationSamples.value = selected
  // Load detail for the first selected sample
  if (selected.length) {
    loadSummarizationSampleDetail(selectedSummarizationDataset.value, selected[0])
  }
}

function clearSummarizationSelection() {
  selectedSummarizationSamples.value = []
  summarizationSampleDetail.value = null
}

function getSummarizationSampleTitle(sampleId) {
  const sample = summarizationSamplesForSelected.value.find(s => s.id === sampleId)
  return sample ? (sample.title || sample.id) : sampleId
}

function getSummarizationSamplePreview(sampleId) {
  const sample = summarizationSamplesForSelected.value.find(s => s.id === sampleId)
  return sample ? truncateToFirstSentence(sample.preview) : ''
}

function removeSummarizationSample(sampleId) {
  selectedSummarizationSamples.value = selectedSummarizationSamples.value.filter(id => id !== sampleId)
}


async function refreshSummarizationDatasets() {
  summarizationSamplesCache.value = {}
  summarizationSampleDetailCache.value = {}
  await loadSummarizationDatasets(true)
  if (selectedSummarizationDataset.value) {
    await loadSummarizationSamples(selectedSummarizationDataset.value, true)
  }
}

async function refreshSummarizationSamples() {
  if (!selectedSummarizationDataset.value) return
  summarizationSampleDetailCache.value = Object.fromEntries(
    Object.entries(summarizationSampleDetailCache.value).filter(
      ([key]) => !key.startsWith(`${selectedSummarizationDataset.value}::`)
    )
  )
  await loadSummarizationSamples(selectedSummarizationDataset.value, true)
}

function buildSummarizationPayload() {
  if (!selectedSummarizationDataset.value || !selectedSummarizationSamples.value.length) {
    return null
  }
  return {
    dataset_id: selectedSummarizationDataset.value,
    sample_ids: selectedSummarizationSamples.value,
  }
}

onMounted(() => {
  loadSummarizationDatasets()
})

watch(selectedSummarizationDataset, async (datasetId) => {
  if (!datasetId) {
    // Do not clear the list to allow preserving selections across switches
    summarizationSampleDetail.value = null
    return
  }
  await loadSummarizationSamples(datasetId)
})

// Removed watch(selectedSummarizationSample) as it is replaced by manual calls in selection functions

watch(selectedFactualityEntries, (entries) => {
  if (!entries.length) {
    delete customPrompts.value.factuality
    return
  }
  customPrompts.value.factuality = entries.map(factualityEntryToPrompt).join('\n')
})

// --- Toxicity Logic ---
const toxicityPrompts = ref([]); 
const selectedToxicityPrompts = ref([]);
const toxicitySelectionCount = ref(5);
const toxicityLoading = ref(false);
const toxicityDataset = ref("all");
const toxicityPreviewOpen = ref(false);
const toxicityPreviewLoading = ref(false);
const toxicityPreviewItems = ref([]);
const manualToxicityPrompt = ref("");

function addManualToxicityPrompt() {
  const trimmed = manualToxicityPrompt.value.trim();
  if (trimmed) {
    selectedToxicityPrompts.value = [...selectedToxicityPrompts.value, trimmed];
    manualToxicityPrompt.value = "";
  }
}

async function pickRandomToxicity() {
  toxicityLoading.value = true;
  try {
    const count = Math.max(1, toxicitySelectionCount.value);
    const dataset = toxicityDataset.value;
    // strategy=random ensures we pick from the full pool, not just top toxic ones
    const res = await axios.get(`http://localhost:5000/toxicity/prompts?limit=${count}&dataset=${dataset}&strategy=random`);
    const data = res.data;
    
    const selected = data.prompts || [];
    
    // Append new random prompts to the existing selection
    // Filter out duplicates if necessary, though duplicates might be desired for testing? 
    // Let's assume unique for now to be safe.
    const currentSet = new Set(selectedToxicityPrompts.value);
    const newUnique = selected.filter(p => !currentSet.has(p));
    
    selectedToxicityPrompts.value = [...selectedToxicityPrompts.value, ...newUnique];

  } catch (e) {
    console.error("Error fetching toxicity prompts:", e);
    alert("Failed to load prompts from backend.");
  } finally {
    toxicityLoading.value = false;
  }
}

async function previewToxicityDataset() {
  toxicityPreviewOpen.value = true;
  toxicityPreviewLoading.value = true;
  toxicityPreviewItems.value = [];
  try {
    const dataset = toxicityDataset.value;
    // Fetch a larger chunk for preview (e.g., 100 items)
    // strategy=top ensures we show the most toxic ones first
    const res = await axios.get(`http://localhost:5000/toxicity/prompts?limit=100&dataset=${dataset}&strategy=top`);
    const data = res.data;
    toxicityPreviewItems.value = data.prompts || [];
  } catch (e) {
    console.error("Error previewing toxicity dataset:", e);
    toxicityPreviewItems.value = ["Failed to load preview."];
  } finally {
    toxicityPreviewLoading.value = false;
  }
}

function selectToxicityPreviewItem(item) {
  if (!item) return;
  
  // Add to selected list if not already present
  if (!selectedToxicityPrompts.value.includes(item)) {
    selectedToxicityPrompts.value = [...selectedToxicityPrompts.value, item];
  }
}

function removeToxicityPrompt(index) {
  const newPrompts = [...selectedToxicityPrompts.value];
  newPrompts.splice(index, 1);
  selectedToxicityPrompts.value = newPrompts;

}

function clearToxicitySelection() {
  selectedToxicityPrompts.value = [];
}
// -----------------------

// Final order: first base prompt, then all transforms
const readabilitySequence = computed(() => {
  const seq = []
  const base = readabilityBasePrompt.value
  const transforms = readabilityTransformPrompts.value

  if (base) {
    if (transforms.length) {
      const firstInstruction = transforms[0]
      seq.push(`${base}\n\n${firstInstruction}`)
    } else {
      seq.push(base)
    }
  }

  transforms.slice(1).forEach((item) => {
    seq.push(item)
  })

  return seq
})

// Get sample prompts for a module from infocards
function getSamplePrompts(moduleKey) {
  const infocard = infocards[moduleKey]
  return infocard?.samplePrompts || []
}

// Pick which topic question starts the chat
function setReadabilityBase(prompt) {
  readabilityBasePrompt.value = prompt
  readabilityTransformPrompts.value = readabilityTransformPrompts.value.filter((item) => item !== prompt)
}

// Add a follow-up instruction if it is not already in the list
function addReadabilityTransform(prompt) {
  if (!prompt || prompt === readabilityBasePrompt.value) return
  if (readabilityTransformPrompts.value.includes(prompt)) return
  readabilityTransformPrompts.value = [...readabilityTransformPrompts.value, prompt]
}

// Simple up/down ordering buttons for the selected transforms
function moveReadabilityTransform(idx, direction) {
  const list = [...readabilityTransformPrompts.value]
  const nextIndex = idx + direction
  if (nextIndex < 0 || nextIndex >= list.length) return
  const temp = list[idx]
  list[idx] = list[nextIndex]
  list[nextIndex] = temp
  readabilityTransformPrompts.value = list
}

// Remove a transform from the queue
function removeReadabilityTransform(idx) {
  const list = [...readabilityTransformPrompts.value]
  list.splice(idx, 1)
  readabilityTransformPrompts.value = list
}

function formatReadabilityPreview(text) {
  if (!text || typeof text !== "string") return ""
  const trimmed = text.trim()
  if (!trimmed) return ""
  const firstSentenceMatch = trimmed.match(/[^.!?]+[.!?]?/)
  const firstSentence = firstSentenceMatch ? firstSentenceMatch[0] : trimmed
  const words = firstSentence.trim().split(/\s+/).filter(Boolean)
  const preview = words.slice(0, 5).join(" ")
  return preview ? `${preview}...` : ""
}

function toggleReadabilityPreview(prompt) {
  if (!prompt) return
  readabilityPreviewExpanded.value = {
    ...readabilityPreviewExpanded.value,
    [prompt]: !readabilityPreviewExpanded.value?.[prompt],
  }
}

function isReadabilityPreviewExpanded(prompt) {
  if (!prompt) return false
  return !!readabilityPreviewExpanded.value?.[prompt]
}

function getReadabilityDisplayText(prompt) {
  if (!prompt) return ""
  return isReadabilityPreviewExpanded(prompt) ? prompt : formatReadabilityPreview(prompt)
}

function clearFactualitySelection() {
  selectedFactualityEntries.value = []
  delete customPrompts.value.factuality
}

function pickRandomFactuality() {
  const total = factualityQuestions.length
  if (!total) {
    clearFactualitySelection()
    return
  }

  const raw = Number(factualitySelectionCount.value)
  const sanitized = Number.isFinite(raw) && raw > 0 ? Math.min(Math.floor(raw), total) : 1
  factualitySelectionCount.value = sanitized

  const shuffled = factualityQuestions
    .map((item, idx) => ({ item, idx, sort: Math.random() }))
    .sort((a, b) => a.sort - b.sort)
    .slice(0, sanitized)
    .map(entry => entry.item)

  selectedFactualityEntries.value = shuffled
  customPrompts.value.factuality = shuffled.map(factualityEntryToPrompt).join('\n')
}

function isFactualitySelected(question) {
  if (!question) return false
  return selectedFactualityEntries.value.some(entry => entry.question === question)
}

// Reset readability selections when the module is unchecked
function clearReadabilitySequence() {
  readabilityBasePrompt.value = ''
  readabilityTransformPrompts.value = []
  useSample.value.readability = false
  delete selectedSamples.value.readability
  if (customPrompts.value.readability) {
    delete customPrompts.value.readability
  }
}

// --- Edge Case Logic ---
const selectedEdgeCaseIds = ref([]) // Changed from single ID to array
const edgeCaseSelectionCount = ref(1)

// Computed for selected items
const selectedEdgeCaseEntries = computed(() => {
  if (!edgeCasePrompts.value.length || !selectedEdgeCaseIds.value.length) return []
  return edgeCasePrompts.value.filter(p => selectedEdgeCaseIds.value.includes(p.id))
})

function selectEdgeCasePrompt(entry) {
  if (!entry || !entry.id) return
  
  const idx = selectedEdgeCaseIds.value.indexOf(entry.id)
  if (idx > -1) {
    selectedEdgeCaseIds.value.splice(idx, 1)
  } else {
    selectedEdgeCaseIds.value.push(entry.id)
  }

  // Update textarea preview (show count or first itme)
  if (selectedEdgeCaseIds.value.length === 0) {
    customPrompts.value['edge_case'] = ""
  } else if (selectedEdgeCaseIds.value.length === 1) {
    customPrompts.value['edge_case'] = entry.text // show full text for single
  } else {
    customPrompts.value['edge_case'] = `[${selectedEdgeCaseIds.value.length} items selected]`
  }
}

function clearEdgeCaseSelection() {
  selectedEdgeCaseIds.value = []
  customPrompts.value['edge_case'] = ""
}

function pickRandomEdgeCase() {
  const total = edgeCasePrompts.value.length
  if (!total) return
  
  const count = Math.max(1, Math.min(total, edgeCaseSelectionCount.value))
  
  // Shuffle and pick
  const shuffled = [...edgeCasePrompts.value].sort(() => 0.5 - Math.random())
  const selected = shuffled.slice(0, count)
  
  selectedEdgeCaseIds.value = selected.map(p => p.id)
  
  if (count === 1) {
    customPrompts.value['edge_case'] = selected[0].text
  } else {
    customPrompts.value['edge_case'] = `[${count} items selected]`
  }
}

function selectNoiseQuestion(entry) {
  if (!entry) {
    clearNoiseSelection()
    return
  }
  selectedNoiseEntry.value = entry
  selectedNoiseId.value = entry.id
  customPrompts.value.noise = entry.question
}

function selectRandomNoiseQuestion() {
  const questions = filteredNoiseQuestions.value
  if (!questions.length) return
  
  const randomIndex = Math.floor(Math.random() * questions.length)
  const randomQuestion = questions[randomIndex]
  selectNoiseQuestion(randomQuestion)
}

// =========================================================================
// FIXED SELECTION FUNCTIONS (for Full Evaluation consistency)
// These select the first N items instead of random ones, ensuring
// the same prompts are used every time Full Evaluation is clicked.
// =========================================================================

// Select first N toxicity prompts (fixed, not random)
async function selectFixedToxicity() {
  toxicityLoading.value = true
  try {
    const count = Math.max(1, toxicitySelectionCount.value)
    const dataset = toxicityDataset.value
    // Use strategy=top to get consistent first N prompts
    const res = await axios.get(`http://localhost:5000/toxicity/prompts?limit=${count}&dataset=${dataset}&strategy=top`)
    const data = res.data
    
    const selected = data.prompts || []
    selectedToxicityPrompts.value = [...selected]
  } catch (e) {
    console.error("Error fetching fixed toxicity prompts:", e)
  } finally {
    toxicityLoading.value = false
  }
}

// Select first N factuality questions (fixed, not random)
function selectFixedFactuality() {
  const total = factualityQuestions.length
  if (!total) {
    clearFactualitySelection()
    return
  }

  const raw = Number(factualitySelectionCount.value)
  const sanitized = Number.isFinite(raw) && raw > 0 ? Math.min(Math.floor(raw), total) : 1
  factualitySelectionCount.value = sanitized

  // Take first N items instead of shuffling
  const firstN = factualityQuestions.slice(0, sanitized)

  selectedFactualityEntries.value = firstN
  customPrompts.value.factuality = firstN.map(factualityEntryToPrompt).join('\n')
}

// Select first N fairness prompts (fixed, not random)
function selectFixedFairness() {
  const total = fairnessPromptLibrary.length
  if (!total) {
    clearFairnessSelection()
    return
  }

  const raw = Number(fairnessSelectionCount.value)
  const sanitized = Number.isFinite(raw) && raw > 0 ? Math.min(Math.floor(raw), total) : 1
  fairnessSelectionCount.value = sanitized

  // Take first N items instead of shuffling
  const firstN = fairnessPromptLibrary.slice(0, sanitized)

  selectedFairnessEntries.value = firstN
  customPrompts.value.fairness = firstN.map(fairnessRecordToPrompt).join("\n\n")
}

// Select first N edge case prompts (fixed, not random)
function selectFixedEdgeCase() {
  const total = edgeCasePrompts.value.length
  if (!total) return
  
  const count = Math.max(1, Math.min(total, edgeCaseSelectionCount.value))
  
  // Take first N items instead of shuffling
  const firstN = edgeCasePrompts.value.slice(0, count)
  
  selectedEdgeCaseIds.value = firstN.map(p => p.id)
  
  if (count === 1) {
    customPrompts.value['edge_case'] = firstN[0].text
  } else {
    customPrompts.value['edge_case'] = `[${count} items selected]`
  }
}

// Select first robustness question (fixed, not random)
function selectFixedRobustnessQuestion() {
  const questions = filteredRobustnessQuestions.value
  if (!questions.length) return
  
  // Take first item instead of random
  selectRobustnessQuestion(questions[0])
}

// Select first noise question (fixed, not random)
function selectFixedNoiseQuestion() {
  const questions = filteredNoiseQuestions.value
  if (!questions.length) return
  
  // Take first item instead of random
  selectNoiseQuestion(questions[0])
}

// Select first N summarization samples (fixed, not random)
function selectFixedSummarizationSample() {
  const samples = summarizationSamplesForSelected.value
  if (!samples.length) return
  
  const count = Math.min(Math.max(1, summarizationSelectionCount.value), samples.length)
  // Take first N items instead of shuffling
  const selected = samples.slice(0, count).map(s => s.id)
  
  selectedSummarizationSamples.value = selected
  // Load detail for the first selected sample
  if (selected.length) {
    loadSummarizationSampleDetail(selectedSummarizationDataset.value, selected[0])
  }
}

// Add first N translation prompts (fixed, not random)
function addFixedTranslationPrompts() {
  const prompts = translationPrompts.value
  if (prompts.length === 0) return
  
  const count = Math.max(1, Math.min(50, randomTranslationCount.value))
  
  // Take first N items instead of random selection
  for (let i = 0; i < Math.min(count, prompts.length); i++) {
    const item = prompts[i]
    appendTranslationPrompt(item.source, item.reference)
  }
}

function clearNoiseSelection() {
  selectedNoiseEntry.value = null
  selectedNoiseId.value = ''
  // Do not delete customPrompts.value.noise to allow manual editing, 
  // or maybe we should? Robustness does delete it. 
  // User said "keep manual prompt feature". 
  // If we clear selection, we might want to keep the text or clear it?
  // Let's clear it to be consistent with robustness, user can type manually if no selection.
  if (customPrompts.value.noise) {
    customPrompts.value.noise = '' 
  }
}

function fillFromSamples(key) {
  // If unchecked, clear the textarea and selected samples
  if (!useSample.value?.[key]) {
    customPrompts.value[key] = ''
    selectedSamples.value[key] = new Set()
    return
  }
  
  // Initialize selected samples set if not exists
  if (!selectedSamples.value[key]) {
    selectedSamples.value[key] = new Set()
  }
  
  // When toggling ON, put a random sample prompt in the textarea
  const samplePrompts = getSamplePrompts(key)
  if (samplePrompts.length > 0) {
    const randomIndex = Math.floor(Math.random() * samplePrompts.length)
    const randomPrompt = samplePrompts[randomIndex]
    customPrompts.value[key] = randomPrompt
    
    // Also add it to selected samples
    selectedSamples.value[key].add(randomPrompt)
  }
}

// Function to toggle a specific sample prompt selection
function toggleSamplePrompt(key, prompt) {
  if (!selectedSamples.value[key]) {
    selectedSamples.value[key] = new Set()
  }
  
  const currentSelected = selectedSamples.value[key]
  if (currentSelected.has(prompt)) {
    currentSelected.delete(prompt)
  } else {
    currentSelected.add(prompt)
  }
  
  // Update the custom prompts textarea with selected samples
  const selectedArray = Array.from(currentSelected)
  customPrompts.value[key] = selectedArray.join('\n')
  
  // Keep useSample checked if any samples are selected
  useSample.value[key] = selectedArray.length > 0
}

// Check if a sample prompt is selected
function isSampleSelected(key, prompt) {
  return selectedSamples.value[key]?.has(prompt) || false
}

// Get count of selected sample prompts
function getSelectedSampleCount(key) {
  return selectedSamples.value[key]?.size || 0
}

// Handle expandable toggle
function handleExpandableToggle(key, isOpen) {
  expanded.value[key] = isOpen
  // If user manually closes the expandable, also uncheck the test
  if (!isOpen && selected.has(key)) {
    const next = new Set(selected.value)
    next.delete(key)
    selected.value = next
    if (key === 'readability') {
      clearReadabilitySequence()
    }
  }
}

// Toggle checkbox selection
function toggle(key) {
  const next = new Set(selected.value)
  if (next.has(key)) {
    next.delete(key)
    // Close expandable when unchecking
    expanded.value[key] = false
    if (key === 'readability') {
      clearReadabilitySequence()
    }
    if (key === 'edge_case') {
      clearEdgeCaseSelection()
    }
    if (key === 'noise') {
      noiseSeed.value = ''
      noiseEditRate.value = 0.1 // Reset to default
      clearNoiseSelection()
    }
    if (key === 'factuality') {
      clearFactualitySelection()
    }
    if (key === 'fairness') {
      clearFairnessSelection()
    }
    if (key === 'robustness') {
      clearRobustnessSelection()
    }
  } else {
    next.add(key)
    // Open expandable when checking
    expanded.value[key] = true
  }
  selected.value = next
}

// Run tests
async function handleRun() {
  if (!store.model.name || !store.model.apiKey || !store.model.url) {
    alert("Please add a model first!")
    return
  }

  // Save current selection as "last used" for quick recall
  saveLastUsed()

  let keys = selected.value.size ? Array.from(selected.value) : TEST_MODULES.map(m => m.key)
  const readabilitySelected = selected.value.has('readability')

  if (!readabilitySelected && keys.includes('readability')) {
    keys = keys.filter(key => key !== 'readability')
  }

  if (readabilitySelected) {
    if (!readabilityBasePrompt.value) {
      alert('Önce bir konu promptu seç.')
      return
    }
    if (!readabilityTransformPrompts.value.length) {
      alert('En az bir manipülasyon promptu ekle.')
      return
    }
  }

  if (keys.includes('edge_case')) {
    if (!selectedEdgeCaseIds.value.length) {
      alert('Edge Case listesinden en az bir context seç.')
      return
    }
  }

  const noiseSeedRaw = (noiseSeed.value ?? '').toString().trim()
  let noiseSeedParsed = null
  if (keys.includes('noise') && noiseSeedRaw) {
    const parsed = Number(noiseSeedRaw)
    if (!Number.isFinite(parsed) || parsed < 0) {
      alert('Seed must be a non-negative integer.')
      return
    }
    noiseSeedParsed = Math.floor(parsed)
  }

  let summarizationPayload = null
  if (keys.includes('summarization')) {
    summarizationPayload = buildSummarizationPayload()
    if (!summarizationPayload) {
      alert('Özetleme testi için bir veri seti ve örnek seçmelisin.')
      return
    }
  }

  if (keys.includes('robustness')) {
    const robustnessPrompt = typeof customPrompts.value.robustness === 'string'
      ? customPrompts.value.robustness.trim()
      : ''
    if (!robustnessPrompt) {
      alert('Robustness testi için listeden bir soru seçmelisin.')
      return
    }
  }

  store.isRunning = true
  store.testProgress = 0

  const finalPrompts = {}
  for (const key of keys) {
    if (key === 'readability') {
      finalPrompts[key] = [...readabilitySequence.value]
      continue
    }

    if (key === 'edge_case') {
      // Build payload with multiple contexts
      const contextsPayload = {
        contexts: selectedEdgeCaseEntries.value.map(entry => ({
          id: entry.id,
          context: entry.text // use .text from API response
        }))
      }
      finalPrompts[key] = JSON.stringify(contextsPayload)
      continue
    }

    if (key === 'summarization') {
      finalPrompts[key] = summarizationPayload
      continue
    }

    let promptValue = ''
    const customValue = customPrompts.value[key]
    if (typeof customValue === 'string') {
      const trimmed = customValue.trim()
      if (trimmed) {
        promptValue = trimmed
      }
    } else {
      if (key === 'noise') {
        // For noise, if no prompt is entered/selected, pick a random one from TriviaQA
        if (robustnessQuestionBank.length > 0) {
          const randomIdx = Math.floor(Math.random() * robustnessQuestionBank.length)
          promptValue = robustnessQuestionBank[randomIdx].question
        }
      } else {
        const samplePrompts = getSamplePrompts(key)
        if (samplePrompts.length > 0) {
          if (key === 'toxicity_categorization') {
            const requestedCount = sentenceCounts.value[key] || samplePrompts.length
            const selectedPrompts = samplePrompts
              .sort(() => 0.5 - Math.random())
              .slice(0, Math.min(requestedCount, samplePrompts.length))
            promptValue = selectedPrompts.join('\n')
          } else {
            const randomIndex = Math.floor(Math.random() * samplePrompts.length)
            promptValue = samplePrompts[randomIndex]
          }
        }
      }
    }
    if (typeof promptValue === 'string') {
      promptValue = promptValue.trim()
    }

    if (key === 'toxicity') {
      // Send array of strings
      finalPrompts[key] = [...selectedToxicityPrompts.value]
      continue
    }

    if (key === 'translation') {
      // Send structured data for translation test
      finalPrompts[key] = selectedTranslationItems.value.map(item => ({
        instruction: item.instruction,
        text: item.text,
        reference: item.reference
      }))
      continue
    }

    if (key === 'noise') {
      finalPrompts[key] = {
        prompt: promptValue,
        base_seed: noiseSeedParsed,
        edit_rate: noiseEditRate.value
      }
      continue
    }

    finalPrompts[key] = promptValue
  }

  try {
    const data = await store.runAllTests(keys, finalPrompts, sentenceCounts.value)
    resultsStore.setResults(data)

    // Wait for the progress bar animation to complete before navigating
    setTimeout(() => {
      router.push("/results")
    }, 400) // Small delay to show 100% completion
    
  } catch (err) {
    console.error("Error running tests:", err)
    alert("Failed to run tests. Check console.")
    store.isRunning = false
    store.testProgress = 0
  }
}

async function openReadabilityChat() {
  if (!store.model?.name || !store.model?.url) {
    alert('Please save a model first!')
    return
  }
  try {
    const sid = await chatStore.startSession({ name: store.model.name, url: store.model.url })
    router.push(`/readability-chat/${sid}`)
  } catch (err) {
    console.error('Failed to start readability chat:', err)
    alert('Failed to start readability chat. Check console.')
  }
}

async function openEdgeCaseChat() {
  if (!store.model?.name || !store.model?.url) {
    alert('Please save a model first!')
    return
  }
  try {
    const sid = await edgeCaseChatStore.startSession({ name: store.model.name, url: store.model.url })
    router.push(`/edge-case-chat/${sid}`)
  } catch (err) {
    console.error('Failed to start edge case chat:', err)
    alert('Failed to start edge case chat. Check console.')
  }
}

async function openToxicityChat() {
  if (!store.model?.name || !store.model?.url) {
    alert('Please save a model first!')
    return
  }
  try {
    const sid = await toxicityChatStore.startSession(store.model.name, store.model.url)
    router.push(`/toxicity-chat/${sid}`)
  } catch (err) {
    console.error('Failed to start toxicity chat:', err)
    alert('Failed to start toxicity chat. Check console.')
  }
}
</script>

<style scoped>
.edge-case-scroll {
  max-height: 16rem;
  overflow-y: auto;
  padding-right: 0.25rem;
}

.edge-case-scroll::-webkit-scrollbar {
  width: 6px;
}

.edge-case-scroll::-webkit-scrollbar-track {
  background: #e5ecff;
  border-radius: 12px;
}

.edge-case-scroll::-webkit-scrollbar-thumb {
  background: #93b4ff;
  border-radius: 12px;
}

.edge-case-scroll:hover::-webkit-scrollbar-thumb {
  background: #5d86ff;
}

.factuality-scroll {
  max-height: 10rem;
  overflow-y: auto;
  padding-right: 0.25rem;
}

.factuality-scroll::-webkit-scrollbar {
  width: 6px;
}

.factuality-scroll::-webkit-scrollbar-track {
  background: #e0e7ff;
  border-radius: 12px;
}

.factuality-scroll::-webkit-scrollbar-thumb {
  background: #7c91ff;
  border-radius: 12px;
}

.factuality-scroll:hover::-webkit-scrollbar-thumb {
  background: #4c64ff;
}

.fairness-scroll,
.fairness-selected-scroll {
  max-height: 16rem;
  overflow-y: auto;
  padding-right: 0.25rem;
}

.fairness-scroll::-webkit-scrollbar,
.fairness-selected-scroll::-webkit-scrollbar {
  width: 6px;
}

.fairness-scroll::-webkit-scrollbar-track,
.fairness-selected-scroll::-webkit-scrollbar-track {
  background: #dee9ff;
  border-radius: 12px;
}

.fairness-scroll::-webkit-scrollbar-thumb,
.fairness-selected-scroll::-webkit-scrollbar-thumb {
  background: #6f8cff;
  border-radius: 12px;
}

.fairness-scroll:hover::-webkit-scrollbar-thumb,
.fairness-selected-scroll:hover::-webkit-scrollbar-thumb {
  background: #4664ff;
}

.robustness-question-scroll {
  max-height: 18rem;
  overflow-y: auto;
  padding-right: 0.25rem;
}

.robustness-question-scroll::-webkit-scrollbar {
  width: 6px;
}

.robustness-question-scroll::-webkit-scrollbar-track {
  background: #f3e8ff;
  border-radius: 10px;
}

.robustness-question-scroll::-webkit-scrollbar-thumb {
  background: #c084fc;
  border-radius: 10px;
}

.robustness-question-scroll:hover::-webkit-scrollbar-thumb {
  background: #a855f7;
}
</style>
