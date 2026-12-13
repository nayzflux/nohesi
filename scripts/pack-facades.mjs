// Match complete triangles of the game mesh to rings in the City's texture index.
// The LIRIS conversion rounded CC46 eastings/northings to float32 before reprojection.
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { deflateSync } from 'node:zlib'
import { chromium } from 'playwright-core'
import { tileId, unpack } from '../src/lyon.js'
import { nearest } from '../src/road.js'
import models from '../src/map/models.js'

const folder = '.geo/facades/'
const sources = new Map()
const relevantTiles = new Set()
for (const area of ['1ER', '2EME', '3EME', '4EME', '5EME']) {
  const data = JSON.parse(readFileSync(folder + area + '.json'))
  for (const [image, rings] of Object.entries(data)) {
    if (!existsSync(folder + image)) throw new Error('Missing ' + image)
    for (const ring of rings) {
      const [x, , z] = ring[0]
      const key = tileId(x / 10, z / 10)
      for (const d of [-1001, -1000, -999, -1, 0, 1, 999, 1000, 1001]) relevantTiles.add(key + d)
      for (const [a, b, c] of ring) {
        const cell = Math.floor(a / 10) + '/' + b + '/' + Math.floor(c / 10)
        if (!sources.has(cell)) sources.set(cell, [])
        sources.get(cell).push({ image, ring })
      }
    }
  }
}

function match(points) {
  const [x, y, z] = points[0]
  let best = Infinity
  let result
  for (let i = Math.floor((x - 1) / 10); i <= Math.floor((x + 1) / 10); i++) {
    for (let j = Math.floor((z - 3) / 10); j <= Math.floor((z + 3) / 10); j++) {
      for (const { image, ring } of sources.get(i + '/' + y + '/' + j) || []) {
        let total = 0
        const uv = []
        for (const [a, b, c] of points) {
          let closest
          let distance = Infinity
          for (const p of ring) {
            if (p[1] !== b || Math.abs(a - p[0]) > 1 || Math.abs(c - p[2]) > 3) continue
            const d = (a - p[0]) ** 2 + (c - p[2]) ** 2
            if (d >= distance) continue
            distance = d
            closest = p
          }
          if (!closest) break
          total += distance
          uv.push(closest[3], closest[4])
        }
        if (uv.length !== 6 || total >= best) continue
        const area = (uv[2] - uv[0]) * (uv[5] - uv[1]) - (uv[4] - uv[0]) * (uv[3] - uv[1])
        if (Math.abs(area) < 0.00015) continue
        result = { image, uv }
        best = total
      }
    }
  }
  return result
}

const matches = new Map()
for (const key of relevantTiles) {
  if (!models[key]) continue
  const objects = unpack(models[key])
  objects.forEach(([bridge, xyz, indices], id) => {
    if (bridge) return
    for (let i = 0; i < indices.length; i += 3) {
      const points = indices.slice(i, i + 3).map(n => xyz.slice(n * 3, n * 3 + 3))
      const [a, b, c] = points
      const area = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
      if (Math.abs(area) > 160) continue
      const face = match(points)
      if (!face) continue
      const x = (a[0] + b[0] + c[0]) / 30
      const z = (a[2] + b[2] + c[2]) / 30
      const street = nearest(x, z, -1, 34, -1, undefined, q => !q.tunnel)
      if (!street) continue
      if (!matches.has(face.image)) matches.set(face.image, [])
      matches.get(face.image).push({ key, id, i, uv: face.uv })
    }
  })
}

const browser = await chromium.launch({ channel: 'chrome' })
const tiles = {}
const atlases = []
const grid = 8
const files = [...matches.keys()]
console.log(files.length, 'buildings,', [...matches.values()].flat().length, 'triangles')
try {
  const page = await browser.newPage()
  for (let start = 0; start < files.length; start += grid * grid) {
    await page.evaluate(grid => {
      window.atlas = document.createElement('canvas')
      atlas.width = atlas.height = grid * 320
    }, grid)
    const images = files.slice(start, start + grid * grid)
    for (const [index, name] of images.entries()) {
      const x = index % grid
      const y = Math.floor(index / grid)
      const data = readFileSync(folder + name).toString('base64')
      await page.evaluate(async ({ x, y, data }) => {
        const image = new Image()
        image.src = 'data:image/jpeg;base64,' + data
        await image.decode()
        const context = atlas.getContext('2d')
        context.imageSmoothingQuality = 'high'
        context.drawImage(image, 320 * x, 320 * y, 320, 320)
      }, { x, y, data })
      for (const { key, id, i, uv } of matches.get(name)) {
        const coords = uv.map((v, n) => Math.round((v + (n % 2 ? grid - 1 - y : x)) / grid * 65535))
        tiles[key] ??= {}
        tiles[key][id] ??= {}
        tiles[key][id][i] = [atlases.length, ...coords]
      }
    }
    const webp = await page.evaluate(() => atlas.toDataURL('image/webp', 0.85))
    atlases.push(webp)
    console.log('Atlas', atlases.length, Math.round(webp.length / 1024), 'KiB')
  }
} finally {
  await browser.close()
}
const index = deflateSync(JSON.stringify(tiles)).toString('base64')
const header = '// Métropole de Lyon, CityGML 2018. See public/licences/lyon.txt\n'
writeFileSync('src/map/photos.js', header + 'export const index = "' + index + '"\nexport const atlases = ' + JSON.stringify(atlases) + '\n')
