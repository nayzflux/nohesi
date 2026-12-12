import { defineConfig } from 'vite'

// A classic script with relative assets also works when opening dist/index.html offline.
export default defineConfig({
  base: './',
  build: {
    modulePreload: false,
    rollupOptions: {
      output: { format: 'iife' }
    }
  },
  plugins: [{
    name: 'local-game',
    apply: 'build',
    transformIndexHtml(html) {
      return html.replace('type="module" crossorigin', 'defer').replace('stylesheet" crossorigin', 'stylesheet"')
    }
  }]
})
