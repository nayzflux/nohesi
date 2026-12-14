import { defineConfig } from 'vite'
import { liveTransit } from './scripts/tcl.mjs'
import { privateRooms } from './scripts/rooms.mjs'
import { worksiteFeed } from './scripts/worksites.mjs'
import { liveFeed } from './scripts/live.mjs'
import { streetVersion } from './scripts/street-version.mjs'

// A classic script with relative assets also works when opening dist/index.html offline.
export default defineConfig(async ({command, mode}) => {
  const network = command === 'build' && mode !== 'offline'
  // Only the production compiler needs a second copy of the large map tables.
  const blocks = network
    ? (await import(new URL('./scripts/building-packs.mjs', import.meta.url).href)).buildingPacks()
    : null
  const panorama = network
    ? (await import(new URL('./scripts/panorama-pack.mjs', import.meta.url).href)).panoramaPack()
    : null
  return {
    define: {
      __PANORAMA__: JSON.stringify(panorama?.manifest ?? null),
      __BUILDING_PACKS__: JSON.stringify(blocks?.index ?? null),
      __STREET_VERSION__: JSON.stringify(network ? streetVersion() : '')
    },
    base: './',
    server: { cors: false, watch: { ignored: ['**/.geo/**', '**/.tests/**'] } },
    preview: { cors: false },
    build: {
      modulePreload: false,
      rollupOptions: {
        output: { format: 'iife' }
      }
    },
    plugins: [liveTransit(), privateRooms(), liveFeed(), worksiteFeed(), {
      name: 'local-game',
      apply: 'build',
      buildStart() {
        for (const file of blocks?.files ?? []) this.emitFile(file)
        if (panorama) this.emitFile(panorama.file)
      },
      transformIndexHtml(html) {
        return html.replace('type="module" crossorigin', 'defer').replace('stylesheet" crossorigin', 'stylesheet"')
      }
    }]
  }
})
