import {batchrenderer} from "./batchrender.js"

let scripts

function loadscript(path) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script")
    script.onload = resolve
    script.onerror = () => reject(new Error("Could not load " + path))
    script.src = path
    document.head.append(script)
  })
}

function loadpreview() {
  if (window.nativepreview && window.expandatlas) return Promise.resolve()
  if (!scripts) {
    scripts = (async () => {
      await loadscript("/img2gd/atlas.js")
      await loadscript("/img2gd/render/canvas.js")
      await loadscript("/img2gd/render/webgl.js")
    })().catch(error => {
      scripts = undefined
      throw error
    })
  }
  return scripts
}

async function metadata(url) {
  const response = await fetch(url)
  if (!response.ok) throw new Error("Could not load " + url)
  const stream = response.body.pipeThrough(new DecompressionStream("gzip"))
  return new Response(stream).json()
}

async function loadimage(url) {
  const response = await fetch(url)
  if (!response.ok) throw new Error("Could not load " + url)
  return createImageBitmap(await response.blob(), {premultiplyAlpha:"premultiply", colorSpaceConversion:"none"})
}

/*//////////////////////////////////////////////////////////////////////*/

function viewport(canvas, frame, options) {
  const bounds = options.size || canvas.getBoundingClientRect()
  const density = options.size ? 1 : window.devicePixelRatio || 1
  const width = Math.max(1, Math.round(bounds.width * density))
  const height = Math.max(1, Math.round(bounds.height * density))
  if (canvas.width !== width) canvas.width = width
  if (canvas.height !== height) canvas.height = height
  const context = canvas.getContext("2d", options.size ? {willReadFrequently:true} : undefined)
  context.resetTransform()
  context.clearRect(0, 0, width, height)
  const pad = (options.padding || 0) * density * 2
  const fit = Math.max(0, Math.min((width - pad) / frame.width, (height - pad) / frame.height))
  const factor = Number.isFinite(options.zoom) ? options.zoom * density : fit
  const x = (width - frame.width * factor) / 2 + (options.panx || 0) * density
  const y = (height - frame.height * factor) / 2 + (options.pany || 0) * density
  context.setTransform(factor, 0, 0, factor, x, y)
  return context
}

/*//////////////////////////////////////////////////////////////////////*/

export async function createrenderer(base = "/atlas/") {
  const [, raw, order] = await Promise.all([
    loadpreview(), metadata(base + "objectatlas.gz"), metadata(base + "objectorder.gz")
  ])
  const atlas = window.expandatlas(raw)
  const orders = window.expandorders(order).objects
  const pages = await Promise.all(atlas.sprites.map(name => loadimage(base + name)))
  const batchdraw = batchrenderer(pages)
  const dimensions = pages.map(image => [image.width, image.height])
  const meshes = new Map()
  const translucent = new Map()
  const plans = new WeakMap()
  for (const item of atlas.objects) {
    const [left, bottom, right, top] = item.bounds
    meshes.set(item.id, {...item, meshorder:orders[item.id], centrex:0, centrey:0,
      naturalwidth:right-left, naturalheight:top-bottom})
  }

  function assetfor(id, alpha) {
    const asset = meshes.get(id)
    if (!asset) throw new Error("Missing GD atlas object " + id)
    if (alpha === 255) return asset
    const key = id * 256 + alpha
    if (!translucent.has(key)) {
      translucent.set(key, {...asset, mesh:asset.mesh.map(sprite => ({
        ...sprite, opacity:sprite.opacity * alpha / 255
      }))})
    }
    return translucent.get(key)
  }

  function frameplan(frame, station, changed) {
    let stationplans = plans.get(station)
    if (!stationplans) {
      stationplans = new Map()
      plans.set(station, stationplans)
    }
    const key = frame.id + (changed ? "/changes" : "/all")
    if (stationplans.has(key)) return stationplans.get(key)
    const ids = changed ? frame.added : frame.layers
    const rows = ids.flatMap(id => station.layers[id])
    rows.sort((a,b) => a[12] - b[12] || a[13] - b[13] || a[14] - b[14])
    let rank = 0
    const plan = rows.map((row, i) => {
      const [id,x,y,sx,sy,angle,flipx,flipy,red,green,blue,alpha] = row
      const asset = assetfor(id, alpha)
      if (i && (rows[i-1][12] !== row[12] || rows[i-1][13] !== row[13])) rank++
      const calibration = id === 495 && !frame.gameunits ? 38.4 / 40 : 1
      const width = asset.naturalwidth * sx * calibration * (flipx ? -1 : 1)
      const height = asset.naturalheight * sy * calibration * (flipy ? -1 : 1)
      const radians = angle * Math.PI / 180
      const cos = Math.cos(radians)
      const sin = Math.sin(radians)
      const dx = (Math.abs(width * cos) + Math.abs(height * sin)) / 2
      const dy = (Math.abs(width * sin) + Math.abs(height * cos)) / 2
      return {asset, x, y, width, height, angle, red, green, blue, zlayer:rank,
        left:x - dx, right:x + dx, top:y - dy, bottom:y + dy}
    })
    stationplans.set(key, plan)
    return plan
  }

  function draw(canvas, frame, station, options = {}) {
    const context = viewport(canvas, frame, options)
    const transform = context.getTransform()
    if (transform.a > 0) {
      if (options.clip) {
        context.save()
        context.beginPath()
        context.rect(0,0,frame.width,frame.height)
        context.clip()
      }
      const left = -transform.e / transform.a
      const top = -transform.f / transform.d
      const right = left + canvas.width / transform.a
      const bottom = top + canvas.height / transform.d
      const visible = frameplan(frame, station, options.changed).filter(object =>
        object.right >= left && object.left <= right && object.bottom >= top && object.top <= bottom
      )
      if (visible.length && (!options.size || options.native || !batchdraw(context,visible))) {
        window.nativepreview.renderpreview(context,visible,1,1,pages,dimensions)
      }
      if (options.clip) context.restore()
    }
    context.resetTransform()
  }

  function drawsource(canvas, frame, image, options = {}) {
    const context = viewport(canvas, frame, options)
    context.drawImage(image, 0, 0)
    context.resetTransform()
  }

  return {draw, drawsource}
}
