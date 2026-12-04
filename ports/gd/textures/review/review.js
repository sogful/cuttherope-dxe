import {createrenderer} from "./render.js"
import {reviews} from "./issues.js"
import {variationpanel} from "./variations.js"
import {bindview} from "./view.js"

const $ = name => document.querySelector("." + name)
const tags = ["Low detail","Corrupted","Redundant frame","Object count","Shadow","Other"]
const names = {char_animations:"Om Nom",char_animations2:"Om Nom 2",char_animations3:"Om Nom 3",
  menu_extra_buttons:"Menu icons and flags",obj_star_idle:"Star",obj_bubble:"Bubble"}
const countries = ["Russia","Germany","France","United States","Japan","China","South Korea","Spain","Brazil","Italy","Netherlands","United Nations"]
const country = f => f.name === "menu_extra_buttons" ? countries[f.index-4] || "" : ""
const format = n => n.toLocaleString()
const title = name => names[name] || name.split("/").pop().replaceAll("_"," ").replace(/^./,c => c.toUpperCase())
const pressed = (button,value) => button.setAttribute("aria-pressed",String(value))
const view = location.pathname === "/expansion/" ? "expansion" :
  location.pathname === "/splash/" ? "splash" : new URLSearchParams(location.search).get("view") === "costs" ? "costs" : "cardboard"
const collection = view === "expansion" || view === "costs"
let costs
const cache = new Map()
let frames = [], visible = [], selected, feedback, renderer, catalog, mode = false, scope = "untagged"
let enginepromise, variations, syncnotice, camera, exporting
let generation = 0, playing = false, timer, lastdraw
const button = (text, cls, fn) => {
  const element = document.createElement("button")
  element.className = cls; element.textContent = text; element.onclick = fn
  return element
}
async function json(url) {
  const response = await fetch(url)
  if (!response.ok) throw new Error("Could not load " + url)
  return response.json()
}
function cached(path, loader) {
  if (!cache.has(path)) {
    const promise = loader(path).catch(error => {cache.delete(path); throw error})
    cache.set(path,promise)
    if (cache.size > 28) cache.delete(cache.keys().next().value)
  }
  return cache.get(path)
}
function stationfor(frame) {
  return cached("data/" + (frame.geometry || "stations/" + frame.station + ".json"),json)
}
function picture(path) {
  return cached(path,async url => {
    const response = await fetch(url)
    if (!response.ok) throw new Error("Could not load " + url)
    return createImageBitmap(await response.blob())
  })
}
function halt() {
  playing = false
  clearTimeout(timer)
  window.setgoldtext($("play").querySelector("gold"),"Play")
}
const filters = {allframes:"all",untagged:"untagged",flagged:"flagged",onlyperfect:"perfect",onlyrecheck:"recheck"}
const counts = {untagged:"untaggedcount",flagged:"flagcount",perfect:"perfectcount",recheck:"recheckcount"}
function matches(id) {
  return scope === "all" || (feedback.verdict(id) || "untagged") === scope
}
function countreviews() {
  const totals = {untagged:0,flagged:0,perfect:0,recheck:0}
  for (const frame of frames) {
    totals[feedback.verdict(frame.id) || "untagged"]++
  }
  for (const [state,cls] of Object.entries(counts)) $(cls).textContent = format(totals[state])
}

function library(keep) {
  const term = $("search").querySelector("input").value.trim().toLowerCase()
  visible = frames.filter(f => f === keep || (matches(f.id) &&
    [f.id,title(f.name),country(f),f.index,f.feature,f.boxes].join(" ").toLowerCase().includes(term)))
  const sheets = new Map()
  for (const f of visible) {
    if (!sheets.has(f.name)) sheets.set(f.name,[])
    sheets.get(f.name).push(f)
  }
  const nav = $("sheets")
  const {scrollLeft,scrollTop} = nav
  nav.replaceChildren()
  const sheetcost = items => items.reduce((sum,f) => sum + costs?.frames?.[f.id]?.total,0)
  const entries = [...sheets]
  if (view === "costs") entries.sort((a,b) => sheetcost(b[1])-sheetcost(a[1]))
  for (const [name,items] of entries) {
    const row = button("","sheet",() => select(items[0]))
    row.setAttribute("aria-current",String(selected?.name === name))
    row.title = name
    const thumb = document.createElement("img")
    thumb.className = "thumb"; thumb.src = "data/" + items[0].source; thumb.loading = "lazy"; thumb.alt = ""
    const label = document.createElement("span")
    label.className = "sheetname"; label.textContent = title(name)
    const count = document.createElement("span")
    count.className = "sheetcount"; count.textContent = view === "costs" ? format(sheetcost(items)) : items.length
    row.append(thumb,label,count); nav.append(row)
  }
  nav.scrollLeft = scrollLeft
  nav.scrollTop = scrollTop
  $("collectioncount").textContent = format(visible.length) + " frames"
  countreviews()
  for (const [cls,value] of Object.entries(filters)) pressed($(cls),scope === value)
}
async function costnotes(labels) {
  const endpoint = "api/cost-notes"
  const source = await json(endpoint)
  const picker = $("costcategory"), note = $("costnote")
  picker.replaceChildren(...labels.map(label => new Option(label,label)))
  const notes = reviews(source.issues,paint,endpoint)
  function paint() {
    const id = picker.value
    if (document.activeElement !== note) note.value = notes.get(id).note
    const status = notes.status(id)
    $("costsavestate").textContent = status
    $("costremote").hidden = !status.startsWith("Changed in another")
    $("costretry").hidden = !/^(Save failed|Changed in another)/.test(status)
    $("costretry").textContent = $("costremote").hidden ? "retry save" : "keep my note"
  }
  picker.onchange = paint
  note.oninput = () => notes.update(picker.value,{note:note.value},350)
  $("costretry").onclick = () => notes.resolve(picker.value,true)
  $("costremote").onclick = () => notes.resolve(picker.value,false)
  paint()
}
function filter() {
  halt(); library()
  select(visible.find(f => f.id === selected?.id) || visible[0])
}
function paintfeedback() {
  if (!selected) return
  const item = feedback.get(selected.id)
  pressed($("perfect"),feedback.verdict(selected.id) === "perfect")
  pressed($("recheck"),feedback.verdict(selected.id) === "recheck")
  for (const el of $("tags").children) pressed(el,item.tags.includes(el.textContent))
  if ($("note").value !== item.note) $("note").value = item.note
  const status = feedback.status(selected.id)
  const needssync = syncnotice === selected.id
  $("savestate").textContent = needssync && (!status || status === "Saved") ?
    "Saved to gallery. Isolated game save needs sync." : status
  $("retry").hidden = !/^(Save failed|Changed in another)/.test(status)
  $("remote").hidden = !status.startsWith("Changed in another")
  window.setgoldtext($("retry").querySelector("gold"),$("remote").hidden ? "Retry save" : "Keep my edits")
}
function report(error) {
  $("empty").hidden = false
  $("empty").textContent = error.message || String(error)
}
function showcounts(frame,changes,objects) {
  $("objectcount").textContent = objects == null ? "" : format(objects) + " objects"
  const details = changes ?
    format(frame.changedpixels) + " changed source pixels · " + format(frame.removedpixels) + " removed · " +
    format(frame.redundantpixels) + " unchanged pixels in newly enabled layers" :
    !costs && frame.copies > 1 && objects != null ? frame.copies + " copies · " + format(objects * frame.copies) + " objects total" : ""
  const cost = costs?.frames?.[frame.id]
  const placed = cost && format(cost.total) + " objects in the last build · " + format(cost.copies) +
    " placements (" + Object.entries(cost.scenes).map(([scene,n]) => scene + " " + format(n)).join(", ") + ")"
  const custom = cost && (/^(menu_buttons|menu_options_packed)#/.test(frame.id) ||
    ["menu_pack_selection#0","menu_pause#0","hud_ui#0","hud_ui#12","backgrounds/bgr_01_p1#image"].includes(frame.id))
  const caveat = custom ? "the build fits this artwork separately from the gallery" : ""
  const expansion = frame.boxes && "box " + frame.boxes + " · " + frame.feature
  $("framedetails").textContent = [expansion,placed,caveat,details,frame.reusedfrom != null ? "Uses frame " + frame.reusedfrom : ""].filter(Boolean).join(" · ")
}
function paint() {
  if (!lastdraw || !renderer) return
  const {frame,station,image,changes} = lastdraw
  const variation = variations.active()
  const geometry = variation?.geometry || station
  $("outputcaption").textContent = variation?.name || "GD objects"
  const ids = changes ? frame.added : frame.layers
  const objectcount = ids.reduce((sum,id) => sum + geometry.layers[id].length,0)
  showcounts(frame,changes,objectcount)
  $("perfect").disabled = !!variation
  const source = $("source"), output = $("output")
  renderer.drawsource(source,frame,image,camera.options(source))
  renderer.draw(output,frame,geometry,{...camera.options(output),changed:changes})
}
async function preview() {
  const tick = ++generation, frame = selected
  lastdraw = null
  for (const side of ["source","output"]) {const c = $(side); c.width = c.width}
  if (!frame) return
  const changes = mode && !!frame.previous
  $("dimensions").textContent = frame.width + " × " + frame.height + " px"
  showcounts(frame,changes,changes ? undefined : variations.active()?.objects ?? frame.objects)
  try {
    const [station,image,engine] = await Promise.all([stationfor(frame),
      picture("data/" + (changes ? frame.delta : frame.source)),enginepromise])
    if (tick !== generation) return
    renderer = engine
    lastdraw = {frame,station,image,changes}
    paint()
    if (playing) {clearTimeout(timer); timer = setTimeout(advance,frame.duration ? frame.duration*1000 : 175)}
  } catch (error) {
    if (tick === generation) {halt(); $("framedetails").textContent = error.message}
  }
}
function select(frame,autoplay=false) {
  if (!autoplay) halt()
  if (selected?.station !== frame?.station) camera.resetpan()
  if (selected !== frame) $("assetstatus").textContent = ""
  selected = frame
  variations.setframe(frame,catalog.revision)
  $("perfect").disabled = !!variations.active()
  $("outputcaption").textContent = variations.active()?.name || "GD objects"
  $("inspector").hidden = !frame
  $("empty").hidden = !!frame
  if (!frame) {
    ++generation; lastdraw = null
    $("empty").textContent = "No matching frames."
    return
  }
  if (!autoplay) history.replaceState(null,"","#" + encodeURIComponent(frame.id))
  framecontrols(frame)
  paintfeedback(); void preview()
}
function framecontrols(frame) {
  for (const row of $("sheets").children) row.setAttribute("aria-current",String(row.title === frame.name))
  const same = visible.filter(f => f.name === frame.name)
  const picker = $("framepick")
  picker.replaceChildren(...same.map(f => new Option(f.index == null ? "Single image" : "Frame " + f.index + (country(f) ? " · " + country(f) : ""),f.id)))
  picker.value = frame.id
  document.querySelector("h1").title = frame.name
  document.querySelector("h1 pusab").textContent = title(frame.name)
  const at = visible.indexOf(frame)
  $("prev").disabled = at <= 0; $("next").disabled = at < 0 || at === visible.length - 1
  $("play").hidden = same.filter(f => f.station === frame.station).length < 2 || !frame.animated
  $("exportanimation").hidden = !frame.animated
  $("delta").disabled = !frame.previous
  pressed($("delta"),mode && !!frame.previous); pressed($("full"),!mode || !frame.previous)
}
function advance() {
  const strip = visible.filter(f => f.station === selected.station)
  if (strip.length < 2) {halt(); return}
  select(strip[(strip.indexOf(selected)+1)%strip.length],true)
}
function step(direction) {
  const next = visible[visible.indexOf(selected)+direction]
  if (next) select(next)
}
async function downloadasset(mode) {
  if (!selected || exporting || variations.busy()) return
  halt()
  const frame = selected
  const status = $("assetstatus")
  const controls = [$("exportframe"),$("exportanimation")]
  exporting = true
  for (const control of controls) control.disabled = true
  status.textContent = "exporting " + mode + "..."
  try {
    const response = await fetch("api/export",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({id:frame.id,revision:catalog.revision,mode,...variations.selection()})})
    if (!response.ok) {
      const {error} = await response.json().catch(() => ({}))
      throw new Error(error || "could not export the sprite")
    }
    const name = response.headers.get("Content-Disposition")?.match(/filename="([^"]+)"/)?.[1]
    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement("a")
    link.href = url
    link.download = name || mode + ".gdlvl"
    link.click()
    setTimeout(() => URL.revokeObjectURL(url),1000)
    if (frame === selected) status.textContent = mode + " exported"
  } catch (error) {
    if (frame === selected) status.textContent = error.message
  } finally {
    exporting = false
    for (const control of controls) control.disabled = false
  }
}

function bind() {
  $("search").querySelector("input").oninput = filter
  for (const [cls,value] of Object.entries(filters)) $(cls).onclick = () => {
    scope = value
    filter()
  }
  for (const value of ["perfect","recheck"]) $(value).onclick = () => {
    halt()
    feedback.setverdict(selected.id,value)
  }
  $("prev").onclick = () => step(-1); $("next").onclick = () => step(1)
  $("framepick").onchange = e => select(visible.find(f => f.id === e.target.value))
  camera = bindview({comparison:$("comparison"),zoom:$("zoom"),canvases:[$("source"),$("output")],
    frame:() => selected,paint,stop:halt})
  $("exportframe").onclick = () => downloadasset("frame")
  $("exportanimation").onclick = () => downloadasset("animation")
  for (const [cls,changed] of [["full",false],["delta",true]]) $(cls).onclick = () => {
    mode = changed; select(selected)
  }
  $("play").onclick = () => {
    if (playing) halt()
    else {playing = true; window.setgoldtext($("play").querySelector("gold"),"Pause"); advance()}
  }
  for (const tag of tags) $("tags").append(button(tag,"issue",() => {
    halt()
    feedback.toggleissue(selected.id,tag)
  }))
  $("note").onblur = () => {
    if (selected && !matches(selected.id) && !feedback.dirty()) filter()
  }
  $("note").onfocus = halt
  $("note").oninput = event => feedback.update(selected.id,{note:event.target.value},350)
  $("retry").onclick = () => feedback.resolve(selected.id,true)
  $("remote").onclick = () => feedback.resolve(selected.id,false)
  $("export").onclick = () => {
    const issues = frames.filter(frame => feedback.active(frame.id)).map(frame => feedback.entry(frame.id))
    const url = URL.createObjectURL(new Blob([JSON.stringify({level:catalog.level,revision:catalog.revision,issues},null,2)],{type:"application/json"}))
    const link = document.createElement("a")
    link.href = url; link.download = view === "expansion" ? "expansion-issues.json" : "cardboard-issues.json"; link.click()
    setTimeout(() => URL.revokeObjectURL(url),1000)
  }
  document.addEventListener("keydown",e => {
    if (e.defaultPrevented || variations.busy() || e.altKey || e.metaKey || e.ctrlKey || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return
    if (["ArrowLeft","ArrowRight"].includes(e.key)) {e.preventDefault(); step(e.key === "ArrowRight" ? 1 : -1)}
  })
  const resize = new ResizeObserver(paint)
  for (const stage of document.querySelectorAll(".stage")) resize.observe(stage)
}
async function start() {
  for (const link of document.querySelectorAll(".collectiontabs a")) {
    if (new URL(link.href).pathname + new URL(link.href).search === location.pathname + location.search) {
      link.setAttribute("aria-current","page")
      document.title = "Texture review · " + link.textContent
    }
  }
  $("allframes").hidden = !collection
  $("costlimit").hidden = view !== "costs"
  if (collection) scope = "all"
  const [data,records,report] = await Promise.all([json("data/index.json"),json("api/issues"),
    view === "costs" ? json("api/costs") : null])
  costs = report
  if (view === "costs" && !costs.frames) throw new Error("Build the Cardboard level to view its object counts.")
  catalog = data
  syncnotice = history.state?.gallery === catalog.revision ? history.state.frame : null
  enginepromise = createrenderer("/atlas/")
  variations = variationpanel({
    engine:() => enginepromise, station:stationfor, source:frame => picture("data/" + frame.source), preview:paint, stop:halt,
    canapply:() => !feedback.dirty(),
    accepted:(result,geometry) => {
      const {issue,revision,station,objectcount,objects,installed} = result
      feedback.accept(issue)
      catalog.revision = revision
      catalog.objectcount = objectcount
      syncnotice = installed === false ? issue.id : null
      const path = station || revision + "/stations/" + selected.station + ".json"
      for (const frame of frames) {
        if (frame.station === selected.station) frame.geometry = path
      }
      selected.objects = objects ?? selected.layers.reduce((sum,id) => sum + geometry.layers[id].length,0)
      cache.set("data/" + path,Promise.resolve(geometry))
      variations.setframe(selected,revision)
      history.replaceState(syncnotice ? {gallery:revision,frame:syncnotice} : null,"")
      library(selected)
      framecontrols(selected)
      if (lastdraw?.frame === selected) {
        lastdraw.station = geometry
        paint()
      } else void preview()
      paintfeedback()
    }
  })
  frames = catalog.frames
  if (view === "costs") {
    const published = Object.entries(costs.frames)
    const ids = new Set(frames.map(frame => frame.id))
    const available = published.filter(([id]) => ids.has(id)).reduce((sum,[,value]) => sum + value.total,0)
    await costnotes(Object.keys(costs.other))
    $("costsummary").hidden = false
    $("costtotals").textContent = [format(costs.total) + " total",format(available) + " reviewable sprite objects",
      ...Object.entries(costs.other).map(([label,n]) => format(n) + " " + label),
      ...(published.some(([id]) => !ids.has(id)) ? [format(costs.total-available-Object.values(costs.other).reduce((a,b) => a+b,0)) + " other sprite objects"] : [])].join("\n")
    frames = frames.filter(f => costs.frames[f.id]).sort((a,b) => costs.frames[b.id].total-costs.frames[a.id].total)
  } else if (!collection) {
    const first = frames.find(f => f.name === "char_animations") || frames[0]
    frames = [...frames].sort((a,b) => Number(b.name === first.name)-Number(a.name === first.name))
  }
  feedback = reviews(records.issues,() => {
    paintfeedback()
    countreviews()
    if (!feedback.dirty() && document.activeElement !== $("note")) {
      const at = Math.max(0,visible.indexOf(selected))
      library()
      if (selected && !matches(selected.id)) select(visible[Math.min(at,visible.length - 1)])
    }
  })
  const linked = frames.find(f => encodeURIComponent(f.id) === location.hash.slice(1))
  if (linked && !collection) scope = feedback.verdict(linked.id) || "untagged"
  bind(); library()
  select(linked || visible[0])
}
start().catch(report)

