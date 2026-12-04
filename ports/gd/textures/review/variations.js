import {rankvariants} from "./similarity.js"

const $ = name => document.querySelector("." + name)

async function post(path, body, signal) {
  const response = await fetch(path, {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify(body), signal
  })
  if (response.ok) return response.json()
  const {error} = await response.json().catch(() => ({}))
  if (response.status === 409) {
    throw new Error("The gallery has changed. Reload the page and generate a new batch.")
  }
  throw new Error(error || "Could not save or generate variations.")
}

/*//////////////////////////////////////////////////////////////////////*/

export function variationpanel({engine,station,source,preview,stop,canapply,accepted}) {
  const panel = $("variantpanel")
  const close = $("variantclose")
  const grid = $("variantgrid")
  const status = $("variantstatus")
  const generate = $("variantgenerate")
  const original = $("variantoriginal")
  const use = $("variantuse")
  const count = $("variantcount")
  const commit = $("variantcommit")
  const tiles = new Map()
  let frame, revision, request, batch, active, applying = false
  let shortfall = ""

  function update() {
    const ready = !!batch && !!tiles.size
    generate.disabled = !frame || !!request || applying
    count.disabled = generate.disabled
    window.updateoptions?.()
    const label = batch ? "Regenerate" : "Variations"
    const face = generate.querySelector("gold")
    if (face.dataset.text !== label) window.setgoldtext(face,label)
    generate.title = batch ? "Generate another batch of variations" : "Generate variations"
    grid.inert = !!request || applying
    original.hidden = !ready
    original.disabled = !active || grid.inert
    commit.hidden = !ready
    use.disabled = !active || grid.inert
  }

  function describe(message) {
    status.textContent = shortfall ? shortfall + " " + message : message
  }

  function choose(entry) {
    active = entry
    for (const [tile,candidate] of tiles) tile.setAttribute("aria-pressed",String(entry === candidate))
    if (entry) describe(entry.name + " of " + tiles.size + " · " + entry.label)
    else describe("Showing the original.")
    update()
    preview()
  }

  function clear() {
    if (request) request.abort()
    request = undefined
    tiles.clear()
    grid.replaceChildren()
    grid.hidden = true
    batch = active = undefined
    shortfall = ""
    panel.hidden = true
    status.textContent = ""
  }

  function setframe(next, version) {
    if (frame?.id === next?.id && revision === version) return
    clear()
    frame = next
    revision = version
    update()
  }

  close.onclick = () => {
    clear()
    update()
    preview()
    generate.focus({preventScroll:true})
  }

  generate.onclick = async () => {
    const selected = frame
    const requested = Number(count.value)
    const input = $("objectlimit")
    if (!$("costlimit").hidden && !input.reportValidity()) return
    const maximum = !$("costlimit").hidden && input.value ? Number(input.value) : undefined
    const current = new AbortController()
    request = current
    panel.hidden = false
    stop()
    update()
    preview()
    status.textContent = "Generating " + requested + " variations..."
    try {
      const [result,base,image,view] = await Promise.all([
        post("api/variations",{id:selected.id,revision,count:requested,maximum},current.signal),
        station(selected),source(selected),engine()
      ])
      if (request !== current) return
      status.textContent = "Comparing shapes and outlines..."
      const entries = variants => variants.map(variant => ({
        ...variant,geometry:{layers:{...base.layers,...variant.layers}}
      }))
      let exhausted = result.exhausted
      const refill = async missing => {
        if (exhausted) return []
        current.signal.throwIfAborted()
        status.textContent = "Finding more distinct variations..."
        const extra = await post("api/variations",{id:selected.id,revision,batch:result.batch,maximum,
          count:Math.min(requested,Math.ceil(missing*1.5))},current.signal)
        exhausted = extra.exhausted
        return entries(extra.variants)
      }
      const {ranked,improved} = await rankvariants(entries(result.variants),selected,image,base,view,
        current.signal,requested,refill)
      if (request !== current) return
      batch = result.batch
      tiles.clear()
      active = undefined
      shortfall = ranked.length < requested ? ranked.length + " of " + requested + " distinct variations available." : ""
      const items = document.createDocumentFragment()
      ranked.forEach((entry,index) => {
        const name = "Variation " + (index + 1)
        const tile = document.createElement("button")
        tile.className = "varianttile"
        tile.classList.toggle("variantgrowth",entry.objects > selected.objects)
        tile.setAttribute("aria-pressed","false")
        const text = document.createElement("span")
        text.textContent = entry.objects.toLocaleString() + " objects"
        const heading = document.createElement("strong")
        heading.textContent = entry.prepared ? entry.label : index === 0 ? "Closest match" : name
        entry.name = name
        tile.title = name + " · " + entry.label
        tile.append(entry.canvas,heading,text)
        tile.onclick = () => choose(entry)
        tiles.set(tile,entry)
        items.append(tile)
      })
      grid.replaceChildren(items)
      grid.hidden = !tiles.size
      if (improved) choose(ranked[0])
      else {
        if (ranked.length) describe("The current sprite scored closest. Select a variation to compare.")
        else status.textContent = "no distinct variations found."
        preview()
      }
    } catch (error) {
      if (request === current) status.textContent = error.message
    } finally {
      if (request === current) {
        request = undefined
        update()
      }
    }
  }

  original.onclick = () => choose(undefined)
  use.onclick = async () => {
    if (!active || applying) return
    if (!canapply()) {
      status.textContent = "Wait for your review edits to save before using a variation."
      return
    }
    const id = frame.id
    const choice = active
    applying = true
    const controls = [...document.querySelectorAll(".mast,.library,.titlebar,.toolstrip,.assettools,.feedback,.varianttoolbar,.variantgrid")]
    for (const control of controls) control.inert = true
    update()
    status.textContent = "Saving the variation..."
    try {
      const result = await post("api/variations/select",{id,revision,batch,variation:choice.id})
      accepted(result,choice.geometry)
    } catch (error) {
      status.textContent = error.message
    } finally {
      applying = false
      for (const control of controls) control.inert = false
      update()
      if (panel.hidden) generate.focus({preventScroll:true})
    }
  }
  return {setframe,active:() => panel.hidden ? undefined : active,busy:() => applying,
    selection:() => !panel.hidden && active ? {batch,variation:active.id} : undefined}
}

