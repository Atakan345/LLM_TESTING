import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Basic Vite configuration enabling Vue SFC support
export default defineConfig({
  plugins: [vue()],
  server: {
    fs: {
      // Allow reading files from the project root (needed for summ_eval_100.json access)
      allow: ['..'],
    },
  },
})
