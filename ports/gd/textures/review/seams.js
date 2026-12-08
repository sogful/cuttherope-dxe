import {createrenderer} from "./render.js"

const el = name => document.querySelector("." + name)
const canvas = document.querySelector("canvas")
const neutral = [0,1,1,false,false]
const cache = new Map()
const controls = []
let saved = {}, edits = {}, engine, active, ticket = 0, scheduled = false
const key = part => "backgrounds/bgr_0" + el("box").value + "_p" + part + "#image"
const values = () => edits[key(el("part").value)] || neutral

async function request(url, options) {
  const response = await fetch(url, options)
  if (!response.ok) throw new Error((await response.json()).error || "request failed")
  return response.json()
}

function rgb(row, values) {
  if (!values) return row
  const [dh,ds,dv,sa,va] = values
  const [r,g,b] = row.slice(8,11).map(v => v/255)
  const v = Math.max(r,g,b), d = v-Math.min(r,g,b)
  let h = !d ? 0 : v===r ? (g-b)/d : v===g ? 2+(b-r)/d : 4+(r-g)/d
  h = ((h+dh/60)%6+6)%6
  const clamp = n => Math.min(1, Math.max(0,n))
  const s = v ? d/v : 0
  const ns = clamp(sa ? s+ds : s*ds), nv = clamp(va ? v+dv : v*dv)
  const channel = n => Math.round(255*nv*(1-ns*Math.max(0,Math.min(1,(n+h)%6,4-(n+h)%6))))
  return [...row.slice(0,8),channel(5),channel(3),channel(1),...row.slice(11)]
}

function render() {
  scheduled = false
  if (!active || !engine) return
  const view = Number(el("view").value)
  const height = view===2 ? active.height : 138
  canvas.style.aspectRatio = active.width + "/" + height
  const offset = view===2 ? 0 : active.seams[view]-height/2
  const frame = {id:"seam",width:active.width,height,layers:[0],gameunits:true}
  const palette = el("original").checked ? {} : edits
  const main = palette[key(1)], loop = palette[key(2)]
  const rows = active.rows.map(source => {
    const row = rgb(source,source[12]===-8 ? loop : main)
    return [row[0],row[1],row[2]-offset,...row.slice(3)]
  })
  engine.draw(canvas,frame,{layers:{0:rows}},{clip:true})
}

function redraw() {
  if (!scheduled) {
    scheduled = true
    requestAnimationFrame(render)
  }
}

function sync() {
  const selected = values()
  controls.forEach(({range,number,add},i) => {
    const relative = i && selected[i+2]
    for (const input of [range,number]) {
      input.min = i ? relative ? -1 : 0 : -180
      input.max = i ? relative ? 1 : 2 : 180
      input.value = selected[i]
    }
    if (add) add.checked = relative
  })
  el("apply").disabled = JSON.stringify(edits)===JSON.stringify(saved)
  redraw()
}

function change(i,value) {
  const id = key(el("part").value), next = [...values()]
  next[i] = value
  if (next.every((n,j) => n===neutral[j])) delete edits[id]
  else edits[id] = next
  sync()
}

/*//////////////////////////////////////////////////////////////////////*/

for (const [i,label] of ["Hue","Saturation","Value"].entries()) {
  const group = document.createElement("div")
  group.innerHTML = '<label><span></span><input type="number"></label><label><input type="range"></label>'
  group.querySelector("span").textContent = label
  const [number,range] = group.querySelectorAll("input")
  range.title = label
  const labeltext = document.createElement("span")
  labeltext.hidden = true
  labeltext.textContent = label
  range.parentElement.prepend(labeltext)
  for (const input of [number,range]) {
    input.step = i ? ".01" : "1"
    input.addEventListener(input===number ? "change" : "input",() => {
      if (input.value!=="" && input.validity.valid) change(i,Number(input.value))
      else sync()
    })
  }
  let add
  if (i) {
    const mode = document.createElement("label")
    mode.innerHTML = '<span>Additive</span><input type="checkbox">'
    add = mode.querySelector("input")
    add.onchange = () => {
      const next = [...values()]
      next[i+2] = add.checked
      next[i] = add.checked ? 0 : 1
      edits[key(el("part").value)] = next
      change(i,next[i])
    }
    group.append(mode)
  }
  el("controls").append(group)
  controls.push({number,range,add})
}

async function load() {
  const id = el("box").value, seq = ++ticket
  active = null
  canvas.getContext("2d").clearRect(0,0,canvas.width,canvas.height)
  el("status").textContent = "Loading background..."
  try {
    if (!cache.has(id)) cache.set(id,request("/api/background-preview/"+id))
    const data = await cache.get(id)
    if (seq!==ticket) return
    active = data
    el("status").textContent = ""
    sync()
  } catch (error) {
    cache.delete(id)
    if (seq===ticket) el("status").textContent = error.message
  }
}

el("box").onchange = load
el("view").onchange = redraw
el("part").onchange = sync
el("original").onchange = redraw
el("reset").onclick = () => {
  delete edits[key(el("part").value)]
  sync()
}
el("export").onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(edits,null,2)],{type:"application/json"}))
  const link = Object.assign(document.createElement("a"),{href:url,download:"backgroundhsv.json"})
  link.click()
  setTimeout(() => URL.revokeObjectURL(url),1000)
}
el("apply").onclick = async () => {
  const proposed = structuredClone(edits)
  try {
    const result = await request("/api/background-hsv",{method:"PUT",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({previous:saved,settings:proposed})})
    saved = result.settings
    el("status").textContent = "Saved for the next build."
    sync()
  } catch (error) {el("status").textContent = error.message}
}
new ResizeObserver(redraw).observe(canvas)
try {
  const [renderer,state] = await Promise.all([createrenderer(),request("/api/background-hsv")])
  engine = renderer
  saved = state.settings
  edits = structuredClone(saved)
  await load()
} catch (error) {el("status").textContent = error.message}
