import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { alphaTab } from '@coderline/alphatab-vite'
import { cpSync, mkdirSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { createRequire } from 'node:module'

// Basic Pitch's model (Spotify, Apache-2.0) is served from /basic-pitch/,
// copied from the npm package so it isn't kept twice in git.
function basicPitchModel() {
  const copy = () => {
    const pkg = dirname(createRequire(import.meta.url).resolve('@spotify/basic-pitch/package.json'))
    const out = resolve(__dirname, 'public/basic-pitch')
    mkdirSync(out, { recursive: true })
    for (const f of ['model/model.json', 'model/group1-shard1of1.bin', 'LICENSE']) {
      cpSync(resolve(pkg, f), resolve(out, f.replace('model/', '')))
    }
  }
  return { name: 'basic-pitch-model', buildStart: copy }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), alphaTab(), basicPitchModel()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
