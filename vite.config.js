import { defineConfig } from 'vite'
import { liveTransit } from './scripts/tcl.mjs'
import { streetVersion } from './scripts/street-version.mjs'

// A classic script with relative assets also works when opening dist/index.html offline.
export default defineConfig(({command,mode}) => ({
  define: {
    __STREET_VERSION__: JSON.stringify(command==='build' && mode!=='offline' ? streetVersion() : '')
  },
  base: './',
  build: {
    modulePreload: false,
    rollupOptions: {
      output: { format: 'iife' }
    }
  },
  plugins: [liveTransit(), {
    name: 'local-game',
    apply: 'build',
    transformIndexHtml(html) {
      return html.replace('type="module" crossorigin', 'defer').replace('stylesheet" crossorigin', 'stylesheet"')
    }
  }]
}))
