import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  // Tailwind's own optimiser aims at Safari 16.4 and rewrites `max-width` into a form that
  // older iPhones ignore, taking every screen-size rule with it. Vite minifies for the targets below.
  plugins: [react(), tailwindcss({ optimize: false })],
  build: { target: ['safari15', 'chrome100', 'firefox100'], cssTarget: ['safari15', 'chrome100', 'firefox100'] },
})
