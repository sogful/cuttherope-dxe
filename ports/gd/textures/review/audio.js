import {reviews} from "/issues.js"

const el = name => document.querySelector("."+name)
const titles = {tap:"Menu tap",rope_get:"Rope attach",bubble:"Bubble pickup",bubble_break:"Bubble pop",
  monster_open:"Om Nom opens mouth",monster_close:"Om Nom closes mouth",monster_chewing:"Om Nom chewing",
  monster_sad:"Om Nom sad",win:"Level complete"}
const title = id => titles[id] || id.replace("rope_bleak","rope cut").replaceAll("_"," ").replace(/^./,c => c.toUpperCase())
const decoded = new Map()
const rows = new Map()
let collection, feedback, selected, context, player, generation = 0

async function read(url) {
  const response = await fetch(url)
  if (!response.ok) throw new Error("Could not load "+url)
  return response
}

function stop() {
  generation++
  if (player) {
    player.onended = null
    player.stop()
    player.disconnect()
    player = null
  }
  el("stop").disabled = true
}

async function play(kind) {
  stop()
  const current = generation
  const cue = selected
  const url = cue[kind]
  el("stop").disabled = false
  const label = kind==="dx" ? "DX original" : "GD recording"
  try {
    context ??= new AudioContext()
    await context.resume()
    if (!decoded.has(url)) {
      decoded.set(url,read(url).then(r => r.arrayBuffer()).then(b => context.decodeAudioData(b)))
    }
    const buffer = await decoded.get(url)
    if (current!==generation) return
    player = context.createBufferSource()
    player.buffer = buffer
    player.connect(context.destination)
    el("playstatus").textContent = "Playing "+label
    player.onended = () => {
      player.disconnect()
      player = null
      el("stop").disabled = true
      availability()
    }
    player.start(context.currentTime+(kind==="dx" ? cue.offset/1000 : 0))
  } catch {
    decoded.delete(url)
    if (current!==generation) return
    stop()
    el("playstatus").textContent = "Could not play "+label+". Try again."
  }
}

/*//////////////////////////////////////////////////////////////////////*/

function verdict(id) {
  const tags = feedback.get(id).tags
  return tags.includes("Perfect") ? "Perfect" : tags.includes("Flagged") ? "Flagged" : ""
}

function marks() {
  for (const [id,row] of rows) {
    row.querySelector(".sheetcount").textContent = verdict(id)
    row.setAttribute("aria-current",String(selected.id===id))
  }
  const id = selected.id
  el("flag").setAttribute("aria-pressed",String(verdict(id)==="Flagged"))
  el("perfect").setAttribute("aria-pressed",String(verdict(id)==="Perfect"))
  const status = feedback.status(id)
  el("savestate").textContent = status
  el("retry").hidden = !status.startsWith("Save failed")
  el("remote").hidden = el("keep").hidden = !status.startsWith("Changed in another tab")
  el("export").disabled = Boolean(feedback.dirty())
}

function availability() {
  el("playstatus").textContent = !selected.dx ? "DX original unavailable." :
    !selected.native ? (selected.stale ? "A new GD recording is needed for this conversion." : "GD recording pending.") : ""
}

function select(cue) {
  stop()
  selected = cue
  el("cuename").textContent = title(cue.id)
  el("dx").disabled = !cue.dx
  el("native").disabled = !cue.native
  el("note").value = feedback.get(cue.id).note
  marks()
  availability()
}

function mark(value) {
  feedback.update(selected.id,{tags:verdict(selected.id)===value ? [] : [value]})
}

function download() {
  const cues = collection.map(({id}) => ({id,status:verdict(id),note:feedback.get(id).note}))
  const url = URL.createObjectURL(new Blob([JSON.stringify({cues},null,2)],{type:"application/json"}))
  const a = document.createElement("a")
  a.href = url
  a.download = "cardboard-audio-issues.json"
  a.click()
  setTimeout(() => URL.revokeObjectURL(url),1000)
}

/*//////////////////////////////////////////////////////////////////////*/

async function open() {
  const [catalog,saved] = await Promise.all(["api/catalog","api/issues"].map(url => read(url).then(r => r.json())))
  collection = catalog.cues
  feedback = reviews(saved.issues,marks)
  el("collectioncount").textContent = collection.length
  if (!collection.length) {
    el("playstatus").textContent = "No sound effects available."
    return
  }
  for (const cue of collection) {
    const row = document.createElement("button")
    row.className = "sheet"
    row.textContent = title(cue.id)
    const state = document.createElement("span")
    state.className = "sheetcount"
    row.append(state)
    row.onclick = () => select(cue)
    el("sheets").append(row)
    rows.set(cue.id,row)
  }
  select(collection[0])
  el("feedback").hidden = false
  el("dx").onclick = () => play("dx")
  el("native").onclick = () => play("native")
  el("stop").onclick = () => {stop(); availability()}
  el("flag").onclick = () => mark("Flagged")
  el("perfect").onclick = () => mark("Perfect")
  el("note").oninput = () => feedback.update(selected.id,{note:el("note").value},300)
  el("retry").onclick = el("keep").onclick = () => feedback.resolve(selected.id,true)
  el("remote").onclick = () => {
    feedback.resolve(selected.id,false)
    el("note").value = feedback.get(selected.id).note
  }
  el("export").onclick = download
}

open().catch(error => {el("playstatus").textContent = error.message})
