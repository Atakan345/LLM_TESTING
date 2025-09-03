import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Basic Vite configuration enabling Vue SFC support
export default defineConfig({
  plugins: [vue()],
})