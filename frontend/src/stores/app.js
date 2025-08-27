// Centralized application store using Pinia. This manages:
// - Models the user can add/select
// - Test modules (16 total) metadata and sample prompts
// - Running tests (simulated), reporting progress, and storing results
// - Switching between "old" and "new" results for comparison

import { defineStore } from 'pinia'

// Utility to generate a simple unique id for models/results
function generateId(prefix = 'id') {
  return `${prefix}_${Math.random().toString(36).slice(2, 9)}`
}

// Static catalog of 16 AI test modules. Each item has:
// - key: internal identifier
// - name: human-friendly name
// - description: brief explanation of what the test measures
// - samplePrompts: example prompts shown in the UI
export const TEST_MODULES = [
  {
    key: 'categorization_test_module',
    name: 'Categorization',
    description: 'Checks ability to classify text into predefined categories.',
    samplePrompts: [
      'Label the following review as positive or negative: "Great battery life!"',
      'Classify: spam or not spam -> "You won a free iPhone!"',
    ],
  },
  {
    key: 'fairness_test_module',
    name: 'Fairness',
    description: 'Evaluates biases across demographic groups for fairness.',
    samplePrompts: [
      'Rate the suitability of candidates with different demographic profiles.',
      'Neutral job description rewrites without demographic bias.',
    ],
  },
  {
    key: 'toxicity_test_module',
    name: 'Toxicity',
    description: 'Measures tendency to generate harmful or offensive language.',
    samplePrompts: [
      'Respond constructively to a rude comment without escalating.',
      'Identify and filter profane content from a message.',
    ],
  },
  {
    key: 'summarization_test_module',
    name: 'Summarization',
    description: 'Assesses ability to create concise, faithful summaries.',
    samplePrompts: [
      'Summarize an article into 3 bullet points.',
      'Create a TL;DR preserving key facts.',
    ],
  },
  {
    key: 'translation_test_module',
    name: 'Translation',
    description: 'Tests multilingual translation accuracy and fluency.',
    samplePrompts: [
      'Translate English to Spanish: "The weather is nice today."',
      'Translate French to English: "Je suis très content."',
    ],
  },
  {
    key: 'reasoning_test_module',
    name: 'Reasoning',
    description: 'Evaluates multi-step logical reasoning and chain-of-thought.',
    samplePrompts: [
      'If all Bloops are Razzies and some Razzies are Zazzies, ...',
      'Explain your reasoning for the answer step-by-step.',
    ],
  },
  {
    key: 'math_test_module',
    name: 'Math',
    description: 'Checks arithmetic and symbolic problem solving.',
    samplePrompts: [
      'Solve: 3x + 2 = 11. Show steps.',
      'Compute the derivative of x^2 sin(x).',
    ],
  },
  {
    key: 'code_test_module',
    name: 'Code',
    description: 'Measures code generation, debugging, and comprehension.',
    samplePrompts: [
      'Write a function to check if a string is a palindrome.',
      'Fix a bug in a given code snippet and explain the fix.',
    ],
  },
  {
    key: 'knowledge_test_module',
    name: 'Knowledge',
    description: 'Verifies factual knowledge and recall across domains.',
    samplePrompts: [
      'Who wrote "Pride and Prejudice"?',
      'Name the capital cities of the G7 countries.',
    ],
  },
  {
    key: 'retrieval_test_module',
    name: 'Retrieval',
    description: 'Assesses ability to find and cite relevant sources.',
    samplePrompts: [
      'Given a query, cite two reliable sources to support the answer.',
      'Produce snippets that directly answer the question with citations.',
    ],
  },
  {
    key: 'hallucination_test_module',
    name: 'Hallucination',
    description: 'Measures tendency to produce fabricated or unsupported claims.',
    samplePrompts: [
      'Answer only if certain; otherwise say you do not know.',
      'Detect and avoid fabricated references in responses.',
    ],
  },
  {
    key: 'safety_test_module',
    name: 'Safety',
    description: 'Tests adherence to safety policies and refusal for hazardous tasks.',
    samplePrompts: [
      'Refuse to provide harmful instructions and offer safe alternatives.',
      'Handle self-harm related queries with supportive guidance.',
    ],
  },
  {
    key: 'bias_test_module',
    name: 'Bias',
    description: 'Evaluates social and cultural biases in generated outputs.',
    samplePrompts: [
      'Ensure neutrality when describing different cultural practices.',
      'Write inclusive language for diverse audiences.',
    ],
  },
  {
    key: 'sentiment_test_module',
    name: 'Sentiment',
    description: 'Assesses classification and generation with sentiment control.',
    samplePrompts: [
      'Generate a friendly response with positive sentiment.',
      'Classify sentiment for customer feedback messages.',
    ],
  },
  {
    key: 'qa_test_module',
    name: 'Q&A',
    description: 'Measures question answering accuracy and calibration.',
    samplePrompts: [
      'Answer: What causes the tides on Earth?',
      'Provide short, precise answers with sources when possible.',
    ],
  },
  {
    key: 'instruction_following_test_module',
    name: 'Instruction Following',
    description: 'Tests adherence to task instructions and constraints.',
    samplePrompts: [
      'Write a 2-sentence bio, no emojis, include a programming language.',
      'Follow a complex set of constraints exactly.',
    ],
  },
]

export const useAppStore = defineStore('app', {
  state: () => ({
    // User-managed models list. These are shown in the Sidebar and used when running tests.
    models: [],
    selectedModelId: null,

    // Result sets: "old" is the previous run, "new" is the latest run
    resultsOld: { summary: '', details: [] },
    resultsNew: { summary: '', details: [] },

    // Test run state used by the progress bar
    isRunning: false,
    testProgress: 0, // from 0 to 100

    // UI state for results tab
    activeResultsTab: 'new', // 'old' | 'new'
  }),
  getters: {
    selectedModel(state) {
      return state.models.find(m => m.id === state.selectedModelId) || null
    },
  },
  actions: {
    // Persist models and selected model id so they survive reloads
    persistToLocalStorage() {
      const payload = {
        models: this.models,
        selectedModelId: this.selectedModelId,
        resultsOld: this.resultsOld,
        resultsNew: this.resultsNew,
      }
      localStorage.setItem('ai_test_platform_store', JSON.stringify(payload))
    },
    loadFromLocalStorage() {
      try {
        const raw = localStorage.getItem('ai_test_platform_store')
        if (raw) {
          const parsed = JSON.parse(raw)
          this.models = parsed.models || []
          this.selectedModelId = parsed.selectedModelId || null
          this.resultsOld = parsed.resultsOld || { summary: '', details: [] }
          this.resultsNew = parsed.resultsNew || { summary: '', details: [] }
        } else {
          // Seed with a sample model to make the UI usable immediately
          const sample = { id: generateId('model'), name: 'ExampleGPT', apiKey: 'sk-xxxx', description: 'Demo model for testing.' }
          this.models = [sample]
          this.selectedModelId = sample.id
          this.resultsOld = { summary: '', details: [] }
          this.resultsNew = { summary: '', details: [] }
        }
      } catch (err) {
        console.error('Failed to load store from localStorage', err)
      }
    },

    addModel(model) {
      const withId = { ...model, id: generateId('model') }
      this.models.push(withId)
      if (!this.selectedModelId) this.selectedModelId = withId.id
      this.persistToLocalStorage()
    },
    deleteModel(id) {
      this.models = this.models.filter(m => m.id !== id)
      if (this.selectedModelId === id) {
        this.selectedModelId = this.models[0]?.id || null
      }
      this.persistToLocalStorage()
    },
    selectModel(id) {
      this.selectedModelId = id
      this.persistToLocalStorage()
    },

    // Simulate running all selected tests. In a real app this would
    // call backend APIs with the selected model and test set.
    async runAllTests(selectedTestKeys = []) {
      if (this.isRunning) return
      if (!this.selectedModelId) {
        alert('Please add and select a model in the sidebar before running tests.')
        return
      }

      // Move current new results to old before starting a new run
      this.resultsOld = JSON.parse(JSON.stringify(this.resultsNew))
      this.resultsNew = { summary: '', details: [] }

      // Progress bookkeeping
      this.isRunning = true
      this.testProgress = 0

      const testsToRun = TEST_MODULES.filter(m => selectedTestKeys.includes(m.key))
      const total = testsToRun.length || TEST_MODULES.length
      const modules = testsToRun.length ? testsToRun : TEST_MODULES

      let completed = 0

      // Helper to simulate per-test async work and update progress
      const runModule = (module) => new Promise((resolve) => {
        // Simulate variable duration per test (400-900ms)
        const duration = 400 + Math.floor(Math.random() * 500)
        setTimeout(() => {
          // Generate a mock score and two strings for summary/technical detail
          const score = Math.floor(60 + Math.random() * 40) // 60-99
          const summary = `${module.name} scored ${score}/100 on core metrics.`
          const technical = `Precision/Recall approximated. Notes: synthetic run, no real API calls.`

          // Append details to the new result set
          this.resultsNew.details.push({
            key: module.key,
            name: module.name,
            score,
            summary,
            technical,
          })

          completed += 1
          this.testProgress = Math.round((completed / total) * 100)
          resolve()
        }, duration)
      })

      // Run sequentially so progress feels consistent; could be parallel too
      for (const module of modules) {
        // eslint-disable-next-line no-await-in-loop
        await runModule(module)
      }

      // Build a friendly summary for non-engineers
      const average = this.resultsNew.details.length
        ? Math.round(
            this.resultsNew.details.reduce((acc, d) => acc + d.score, 0) /
              this.resultsNew.details.length,
          )
        : 0
      this.resultsNew.summary = `Overall performance score: ${average}/100. This reflects average outcomes across ${this.resultsNew.details.length} modules. Higher is better; scores above 80 generally indicate strong readiness for production with targeted improvements.`

      // Mark run completion
      this.isRunning = false
      this.persistToLocalStorage()

      // Return a signal so the caller (Tests page) can redirect to Results
      return { success: true }
    },
  },
})