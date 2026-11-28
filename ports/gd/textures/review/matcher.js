import {createrenderer} from "./render.js"
import {contains,handles,matchversion,normalizeproject,screenpoint,worldplacement} from "./matchlayout.js"

const $ = name => document.querySelector("." + name)
const canvas = $("matchcanvas")
const context = canvas.getContext("2d")
const frames = new Map()
const previews = new Map()
const undo = []
const storage = "gd-matcher-v1"
const fields = ["label","x","y","width","height","angle","opacity"]
const cropfields = ["x","y","width","height"]
const actions = ["duplicate","up","down","hide","remove","clear"]
const captures = new Set(["home","boxes","levels","options","language","pause","results","gameplay"])
let project, reference, active, drag, engine, database
let openrevision = 0, zoom = 1, panx = 0, pany = 0, animation = 0

const selected = () => project?.placements.find(place => place.key === active)
const label = place => place.label || place.sprite
const rounded = value => Number(value.toFixed(3))
const status = text => {$("matchstatus").textContent = text}

function projectkey(info) {
  return storage + "/" + JSON.stringify([info.name,info.width,info.height])
}

function saved(key) {
  try {
    const text = localStorage.getItem(key)
    return text ? normalizeproject(JSON.parse(text),frames) : undefined
  } catch {
    return undefined
  }
}

function persist() {
  try {
    localStorage.setItem(storage,JSON.stringify(project))
    localStorage.setItem(projectkey(project.reference),JSON.stringify(project))
  } catch {
    status("Browser storage is unavailable. Export this layout to keep it.")
  }
}

function disk() {
  database ??= new Promise((resolve,reject) => {
    const request = indexedDB.open(storage,1)
    request.onupgradeneeded = () => request.result.createObjectStore("references")
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
  return database
}

async function photostore(info,blob) {
  const db = await disk()
  return new Promise((resolve,reject) => {
    const transaction = db.transaction("references",blob ? "readwrite" : "readonly")
    const store = transaction.objectStore("references")
    const key = projectkey(info)
    const request = blob ? store.put(blob,key) : store.get(key)
    transaction.oncomplete = () => resolve(request.result)
    transaction.onabort = () => reject(transaction.error)
  })
}

/*//////////////////////////////////////////////////////////////////////*/

async function json(url) {
  const response = await fetch(url)
  if (!response.ok) throw new Error("Could not load " + url)
  return response.json()
}

function preview(place) {
  const frame = frames.get(place.sprite)
  if (!previews.has(frame.id)) {
    const entry = {image:null}
    previews.set(frame.id,entry)
    const path = frame.geometry || "stations/" + frame.station + ".json"
    engine ??= createrenderer()
    Promise.all([engine,json("/data/" + path)]).then(([renderer,station]) => {
      const size = Math.min(1,1280/Math.max(frame.width,frame.height))
      const surface = document.createElement("canvas")
      renderer.draw(surface,frame,station,{size:{width:frame.width*size,height:frame.height*size}})
      entry.image = surface
      schedule()
    }).catch(error => {
      previews.delete(frame.id)
      engine = undefined
      status("Could not render " + place.sprite + ". " + error.message)
    })
  }
  return previews.get(frame.id).image
}

function syncassets() {
  const terms = $("assetsearch").value.toLowerCase().trim().split(/\s+/)
  const menus = $("menufilter").checked
  const matches = [...frames.values()].filter(frame =>
    (!menus || /^(menu_|bgr_01_cover|hud_ui|confetti_particles|cursor)/.test(frame.name)) &&
    terms.every(word => frame.id.toLowerCase().includes(word)))
  const list = $("matchassets")
  list.replaceChildren(...matches.map(frame => {
    const button = document.createElement("button")
    button.type = "button"
    button.title = frame.id + " · " + frame.width + " × " + frame.height
    const thumbnail = document.createElement("img")
    thumbnail.loading = "lazy"
    thumbnail.alt = ""
    thumbnail.src = "/data/" + frame.source
    const name = document.createElement("span")
    name.textContent = frame.id.replaceAll("_"," ").replace("#"," · ")
    button.append(thumbnail,name)
    button.addEventListener("click",() => add(frame))
    return button
  }))
  if (!matches.length) list.append(Object.assign(document.createElement("p"),{textContent:"No matching sprites."}))
}

function rendering() {
  const bounds = canvas.getBoundingClientRect()
  const pixelratio = window.devicePixelRatio || 1
  const width = Math.max(1,Math.round(bounds.width*pixelratio))
  const height = Math.max(1,Math.round(bounds.height*pixelratio))
  if (canvas.width !== width) canvas.width = width
  if (canvas.height !== height) canvas.height = height
  context.resetTransform()
  context.clearRect(0,0,width,height)
  if (!project) return
  const info = project.reference
  const view = camera()
  context.setTransform(view.scale*pixelratio,0,0,view.scale*pixelratio,view.x*pixelratio,view.y*pixelratio)
  context.fillStyle = "#73716e"
  context.fillRect(0,0,info.width,info.height)
  if (reference) {
    context.globalAlpha = $("referencealpha").valueAsNumber / 100
    context.drawImage(reference,0,0)
    context.globalAlpha = 1
  }
  if (info.crop && $("matchcrop").open) {
    const {x,y,width,height} = info.crop
    context.strokeStyle = "#8deae9"
    context.lineWidth = 1 / view.scale
    context.setLineDash([6/view.scale,3/view.scale])
    context.strokeRect(x,y,width,height)
    context.setLineDash([])
  }
  for (const place of project.placements) {
    if (!place.visible) continue
    const sprite = preview(place)
    if (!sprite) continue
    context.save()
    context.globalAlpha = place.opacity
    context.translate(place.x,place.y)
    context.rotate(place.angle * Math.PI / 180)
    context.drawImage(sprite,-place.width/2,-place.height/2,place.width,place.height)
    context.restore()
  }
  const place = selected()
  if (place?.visible) drawselection(place,view.scale)
}

function drawselection(place,scale) {
  const points = [[-1,-1],[1,-1],[1,1],[-1,1]].map(([x,y]) => screenpoint(place,x*place.width/2,y*place.height/2))
  const grip = handles(place,scale)
  const top = screenpoint(place,0,-place.height/2)
  context.beginPath()
  context.moveTo(points[0].x,points[0].y)
  for (const point of points.slice(1)) context.lineTo(point.x,point.y)
  context.closePath()
  context.moveTo(top.x,top.y)
  context.lineTo(grip.rotate.x,grip.rotate.y)
  context.strokeStyle = "#33200b"
  context.lineWidth = 3 / scale
  context.stroke()
  context.strokeStyle = "#ffe572"
  context.lineWidth = 1 / scale
  context.stroke()
  context.fillStyle = "#ffe572"
  const size = 4 / scale
  context.fillRect(grip.scale.x-size,grip.scale.y-size,size*2,size*2)
  context.beginPath()
  context.arc(grip.rotate.x,grip.rotate.y,size,0,2*Math.PI)
  context.fill()
}

function schedule() {
  if (animation) return
  animation = requestAnimationFrame(() => {
    animation = 0
    rendering()
  })
}

/*//////////////////////////////////////////////////////////////////////*/

function camera() {
  const {width,height} = canvas.getBoundingClientRect()
  const info = project.reference
  const fit = Math.max(.001,Math.min((width-24)/info.width,(height-24)/info.height))
  const scale = fit*zoom
  return {x:(width-info.width*scale)/2+panx,y:(height-info.height*scale)/2+pany,scale}
}

function cursor(event) {
  const {left,top} = canvas.getBoundingClientRect()
  return {x:event.clientX-left,y:event.clientY-top}
}

function imagepoint(position,view) {
  return {x:(position.x-view.x)/view.scale,y:(position.y-view.y)/view.scale}
}

function zoomat(factor,position) {
  if (!project) return
  const old = camera()
  zoom = Math.max(.15,Math.min(48,zoom*factor))
  const ratio = camera().scale / old.scale
  const center = position || {x:canvas.clientWidth/2,y:canvas.clientHeight/2}
  panx = center.x - canvas.clientWidth/2 + (old.x + project.reference.width*old.scale/2 - center.x)*ratio
  pany = center.y - canvas.clientHeight/2 + (old.y + project.reference.height*old.scale/2 - center.y)*ratio
  schedule()
}

function fit() {
  zoom = 1
  panx = pany = 0
  schedule()
}

function remember() {
  undo.push({placements:structuredClone(project.placements),reference:structuredClone(project.reference),active})
  if (undo.length > 32) undo.shift()
  $("match-undo").disabled = false
}

function finish() {
  persist()
  sync()
}

function add(frame) {
  if (!project) {
    status("Open a reference first.")
    $("referencefile").click()
    return
  }
  const {width,height} = project.reference
  const factor = Math.min(width*.27/frame.width,height*.36/frame.height,width/2560)
  remember()
  const place = {key:crypto.randomUUID(),sprite:frame.id,label:"",x:width/2,y:height/2,
    width:frame.width*factor,height:frame.height*factor,angle:0,opacity:.75,visible:true}
  project.placements.push(place)
  active = place.key
  status("")
  finish()
}

function select(place) {
  active = place?.key
  sync()
}

function syncfields() {
  const place = selected()
  $("matchtransform").hidden = !place
  $("no-selection").hidden = !!place
  if (!place) return
  for (const field of fields) {
    const value = place[field]
    $("place-" + field).value = typeof value === "number" ? rounded(value * (field === "opacity" ? 100 : 1)) : value
  }
  const world = worldplacement(place,project.reference)
  $("matchworld").textContent = "GD center " + rounded(world.x) + ", " + rounded(world.y) +
    " · " + rounded(world.width) + " × " + rounded(world.height)
}

function sync() {
  syncfields()
  const placements = project?.placements ?? []
  const place = selected()
  const index = placements.indexOf(place)
  $("matchlayers").replaceChildren(...[...placements].reverse().map(item => {
    const button = document.createElement("button")
    button.type = "button"
    button.textContent = label(item) + (item.visible ? "" : " (hidden)")
    button.title = item.sprite
    button.dataset.hidden = String(!item.visible)
    button.setAttribute("aria-pressed",String(item === place))
    button.addEventListener("click",() => select(item))
    return button
  }))
  for (const action of actions) $("match-" + action).disabled = !place
  $("match-up").disabled = !place || index === placements.length-1
  $("match-down").disabled = !place || index === 0
  $("match-clear").disabled = !placements.length
  $("match-hide").textContent = place?.visible === false ? "Show" : "Hide"
  $("match-undo").disabled = !undo.length
  $("match-export").disabled = !project
  $("match-empty").hidden = !!project
  const info = project?.reference
  $("matchcrop").hidden = !info
  const viewport = info?.crop || info
  const aspect = viewport && Math.abs(viewport.width/viewport.height - 569/320)
  if (viewport) for (const field of cropfields) $("crop-" + field).value = rounded(viewport[field] ?? 0)
  $("matchdimensions").textContent = info ? info.width + " × " + info.height + " px" +
    (aspect > .015 ? " · GD viewport uses unequal X/Y scales" : "") : ""
  schedule()
}

function setcrop(crop) {
  const reference = {...project.reference}
  if (crop) reference.crop = crop
  else delete reference.crop
  try {
    const next = normalizeproject({...project,reference},frames)
    remember()
    project.reference = next.reference
    status("")
    finish()
  } catch (error) {
    status(error.message)
  }
}

function fieldedit(field) {
  const place = selected()
  const input = $("place-" + field)
  if (!place || !input.checkValidity()) {
    syncfields()
    return
  }
  remember()
  const value = field === "label" ? input.value : input.valueAsNumber
  if (field === "width" && $("placelock").checked) place.height *= value/place.width
  if (field === "height" && $("placelock").checked) place.width *= value/place.height
  place[field] = field === "opacity" ? value / 100 :
    field === "angle" ? ((value % 360) + 540) % 360 - 180 : value
  finish()
}

function layeraction(action) {
  if (!project) return
  const place = selected()
  if (!place && action !== "clear") return
  remember()
  const list = project.placements
  const index = list.indexOf(place)
  if (action === "duplicate") {
    const copy = {...place,key:crypto.randomUUID(),x:place.x+8,y:place.y+8}
    list.splice(index+1,0,copy)
    active = copy.key
  } else if (action === "remove") {
    list.splice(index,1)
    active = list[Math.min(index,list.length-1)]?.key
  } else if (action === "hide") {
    place.visible = !place.visible
  } else if (action === "clear") {
    project.placements = []
    active = undefined
  } else {
    const other = index + (action === "up" ? 1 : -1)
    if (other >= 0 && other < list.length) [list[index],list[other]] = [list[other],list[index]]
  }
  finish()
}

/*//////////////////////////////////////////////////////////////////////*/

function pointerdown(event) {
  if (!project || drag || ![0,1].includes(event.button)) return
  const point = cursor(event)
  const view = camera()
  const at = imagepoint(point,view)
  const pan = event.button === 1 || $("match-pan").getAttribute("aria-pressed") === "true"
  let place = selected()
  let action = pan ? "pan" : "move"
  if (!pan) {
    const grips = place?.visible ? handles(place,view.scale) : {}
    for (const [key,grip] of Object.entries(grips)) {
      if (Math.hypot(at.x-grip.x,at.y-grip.y)*view.scale <= 12) action = key
    }
    if (action === "move") {
      place = project.placements.findLast(item => item.visible && contains(item,at.x,at.y))
      select(place)
      if (!place) return
    }
  }
  event.preventDefault()
  canvas.focus({preventScroll:true})
  canvas.setPointerCapture(event.pointerId)
  drag = {id:event.pointerId,action,at,view,point,place,start:place && {...place},panx,pany,changed:false}
  canvas.classList.add("dragging")
}

function pointermove(event) {
  if (event.pointerId !== drag?.id) return
  const {action,at,view,point,place,start} = drag
  const position = cursor(event)
  if (!drag.changed && Math.hypot(position.x-point.x,position.y-point.y) < 2) return
  if (!drag.changed && action !== "pan") remember()
  drag.changed = true
  if (action === "pan") {
    panx = drag.panx+position.x-point.x
    pany = drag.pany+position.y-point.y
  } else {
    const next = imagepoint(position,view)
    if (action === "move") {
      place.x = start.x+next.x-at.x
      place.y = start.y+next.y-at.y
    } else if (action === "rotate") {
      const bearing = sample => Math.atan2(sample.y-start.y,sample.x-start.x)*180/Math.PI
      const angle = start.angle+bearing(next)-bearing(at)
      const step = event.shiftKey ? 15 : 1
      const value = event.shiftKey ? Math.round(angle/step)*step : angle
      place.angle = ((value % 360) + 540) % 360 - 180
    } else {
      const local = (sample) => {
        const rotated = screenpoint({x:0,y:0,angle:-start.angle},sample.x-start.x,sample.y-start.y)
        return {x:rotated.x,y:rotated.y}
      }
      const from = local(at)
      const to = local(next)
      const width = Math.max(.01,start.width+2*(to.x-from.x))
      const height = Math.max(.01,start.height+2*(to.y-from.y))
      if ($("placelock").checked) {
        const factor = Math.max(.01,(width*start.width+height*start.height)/(start.width**2+start.height**2))
        place.width = start.width*factor
        place.height = start.height*factor
      } else {
        place.width = width
        place.height = height
      }
    }
    syncfields()
  }
  schedule()
}

function release(event) {
  if (event.pointerId !== drag?.id) return
  const changed = drag.changed && drag.action !== "pan"
  drag = undefined
  canvas.classList.remove("dragging")
  if (changed) finish()
}

function keyboard(event) {
  if (event.ctrlKey || event.metaKey || event.altKey) return
  const offsets = {ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}
  const place = selected()
  if (place && offsets[event.key]) {
    remember()
    const [x,y] = offsets[event.key]
    const step = event.shiftKey ? 10 : 1
    place.x += x*step
    place.y += y*step
    finish()
  } else if (place && event.key === "Delete") layeraction("remove")
  else if (event.key === "Home") fit()
  else if (event.key === "Escape") select()
  else if (["=","+","-"].includes(event.key)) zoomat(event.key === "-" ? .8 : 1.25)
  else return
  event.preventDefault()
}

/*//////////////////////////////////////////////////////////////////////*/

function changelayout(next) {
  project = next
  active = undefined
  undo.length = 0
  fit()
  sync()
}

function applyreference(bitmap) {
  reference?.close()
  reference = bitmap
  $("match-empty").hidden = !!project
  schedule()
}

async function openimage(blob,name,revision) {
  const bitmap = await createImageBitmap(blob)
  if (revision !== openrevision) {
    bitmap.close()
    return
  }
  const info = {name,width:bitmap.width,height:bitmap.height}
  const next = saved(projectkey(info)) || {version:matchversion,reference:info,placements:[]}
  applyreference(bitmap)
  changelayout(next)
  status("")
  persist()
  photostore(info,blob).catch(() => status("The image is open. Reopen it after reloading this page."))
}

async function restoreimage(info,revision) {
  let blob = await photostore(info).catch(() => null)
  if (openrevision !== revision) return
  const capture = /^reference-windows-([a-z]+)\.png$/.exec(info.name)?.[1]
  if (!blob && captures.has(capture)) {
    const response = await fetch("/references/" + info.name).catch(() => null)
    if (response?.ok) blob = await response.blob()
  }
  if (!blob) {
    status("Open " + info.name + " to see the reference under this layout.")
    return
  }
  const bitmap = await createImageBitmap(blob)
  if (openrevision === revision && bitmap.width === info.width && bitmap.height === info.height) {
    applyreference(bitmap)
    $("savedreference").value = captures.has(capture) ? capture : ""
    return
  }
  bitmap.close()
  if (openrevision === revision) status("Open the original " + info.name + " to restore the overlay.")
}

async function loadcapture(name) {
  const revision = ++openrevision
  try {
    const filename = "reference-windows-" + name + ".png"
    const response = await fetch("/references/" + filename)
    if (!response.ok) throw new Error("Capture unavailable. Open a local reference image.")
    if (openrevision === revision) await openimage(await response.blob(),filename,revision)
  } catch (error) {
    if (openrevision === revision) status(error.message)
  }
}

function exportlayout() {
  const data = {...project,placements:project.placements.map(place => ({
    ...place,gd:worldplacement(place,project.reference)
  }))}
  const blob = new Blob([JSON.stringify(data,null,2) + "\n"],{type:"application/json"})
  const url = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = project.reference.name.replace(/\.[^.]+$/,"") + "-layout.json"
  link.click()
  setTimeout(() => URL.revokeObjectURL(url),1000)
  status("Layout exported.")
}

$("referencefile").addEventListener("change",async event => {
  const [file] = event.target.files
  event.target.value = ""
  if (!file) return
  const revision = ++openrevision
  $("savedreference").value = ""
  try {
    await openimage(file,file.name,revision)
  } catch {
    if (revision === openrevision) status("Could not open that image.")
  }
})
$("match-import").addEventListener("change",async event => {
  const [file] = event.target.files
  event.target.value = ""
  if (!file) return
  const revision = ++openrevision
  try {
    const next = normalizeproject(JSON.parse(await file.text()),frames)
    if (revision !== openrevision) return
    const same = project && projectkey(next.reference) === projectkey(project.reference)
    if (!same) applyreference()
    changelayout(next)
    const name = /^reference-windows-([a-z]+)\.png$/.exec(next.reference.name)?.[1]
    $("savedreference").value = captures.has(name) ? name : ""
    status("Layout imported.")
    persist()
    if (!reference) await restoreimage(next.reference,revision)
  } catch (error) {
    if (revision === openrevision) status("Could not import layout. " + error.message)
  }
})
$("savedreference").addEventListener("change",event => {
  if (event.target.value) loadcapture(event.target.value)
})
$("match-empty").addEventListener("click",() => $("referencefile").click())
$("match-export").addEventListener("click",exportlayout)
$("referencealpha").addEventListener("input",schedule)
$("assetsearch").addEventListener("input",syncassets)
$("menufilter").addEventListener("change",syncassets)
$("match-pan").addEventListener("click",event => {
  const enabled = event.currentTarget.getAttribute("aria-pressed") === "false"
  event.currentTarget.setAttribute("aria-pressed",String(enabled))
  canvas.classList.toggle("panning",enabled)
})
$("match-fit").addEventListener("click",fit)
$("match-zoomout").addEventListener("click",() => zoomat(.8))
$("match-zoomin").addEventListener("click",() => zoomat(1.25))
$("match-undo").addEventListener("click",() => {
  const entry = undo.pop()
  if (!entry) return
  project.placements = entry.placements
  project.reference = entry.reference
  active = entry.active
  finish()
})
$("matchcrop").addEventListener("toggle",schedule)
$("cropform").addEventListener("submit",event => {
  event.preventDefault()
  setcrop(Object.fromEntries(cropfields.map(field => [field,$("crop-" + field).valueAsNumber])))
})
$("crop-center").addEventListener("click",() => {
  const info = project.reference
  const width = Math.min(info.width,info.height*569/320)
  const height = Math.min(info.height,info.width*320/569)
  setcrop({x:(info.width-width)/2,y:(info.height-height)/2,width,height})
})
$("crop-reset").addEventListener("click",() => setcrop())
for (const field of fields) $("place-" + field).addEventListener("change",() => fieldedit(field))
for (const action of actions) $("match-" + action).addEventListener("click",() => layeraction(action))
canvas.addEventListener("pointerdown",pointerdown)
canvas.addEventListener("pointermove",pointermove)
canvas.addEventListener("pointerup",release)
canvas.addEventListener("pointercancel",release)
canvas.addEventListener("lostpointercapture",release)
canvas.addEventListener("keydown",keyboard)
canvas.addEventListener("wheel",event => {
  if (!project) return
  event.preventDefault()
  const amount = event.deltaY * (event.deltaMode === 1 ? 16 : 1)
  zoomat(Math.exp(Math.max(-.7,Math.min(.7,-amount*.002))),cursor(event))
},{passive:false})
new ResizeObserver(schedule).observe(canvas)

try {
  const catalog = await json("/data/index.json")
  for (const frame of catalog.frames) frames.set(frame.id,frame)
  syncassets()
  if (!openrevision) {
    const previous = saved(storage)
    if (previous) {
      changelayout(previous)
      await restoreimage(previous.reference,openrevision)
    } else {
      $("savedreference").value = "home"
      await loadcapture("home")
    }
  }
} catch (error) {
  status(error.message)
}
