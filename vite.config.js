import { defineConfig } from 'vite'
import { liveTransit } from './scripts/tcl.mjs'
import { privateRooms } from './scripts/rooms.mjs'
import { streetVersion } from './scripts/street-version.mjs'

// A classic script with relative assets also works when opening dist/index.html offline.
export default defineConfig(({command,mode}) => ({
  define: {
    __STREET_VERSION__: JSON.stringify(command==='build' && mode!=='offline' ? streetVersion() : '')
  },
  base: './',
  server: { cors:false },
  preview: { cors:false },
  build: {
    modulePreload: false,
    rollupOptions: {
      output: { format: 'iife' }
    }
  },
  plugins: [liveTransit(), privateRooms(), {
    name: 'local-game',
    apply: 'build',
    transformIndexHtml(html) {
      return html.replace('type="module" crossorigin', 'defer').replace('stylesheet" crossorigin', 'stylesheet"')
    }
  }]
}))
