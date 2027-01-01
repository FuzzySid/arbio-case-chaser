import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// VITE_BASE lets the static demo live under a sub-path (for example GitHub Pages: /arbio-case-chaser/).
export default defineConfig({
  base: process.env.VITE_BASE || '/',
  plugins: [react()],
})
