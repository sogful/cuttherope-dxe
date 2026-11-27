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

export function variationpanel({engine,station,source,preview,stop,canapply,refresh}) {
  const panel = $("variantpanel")
  const toggle = $("varianttoggle")
  const grid = $("variantgrid")
  const status = $("variantstatus")
  const generate = $("variantgenerate")
  const original = $("variantoriginal")
  const use = $("variantuse")
  const count = $("variantcount")
  const commit = $("variantcommit")
  const tiles = new Map()
  let frame, revision, request, batch, active, applying = false

  function update() {
    const ready = !!batch && !request
    generate.disabled = !frame || !!request || applying
    count.disabled = generate.disabled
    original.hidden = !ready
    original.disabled = !active || applying
    commit.hidden = !ready
    use.disabled = !active || applying
  }

  function choose(entry) {
    active = entry
    for (const [tile,candidate] of tiles) tile.setAttribute("aria-pressed",String(entry === candidate))
    if (entry) status.textContent = entry.name + " of " + tiles.size + " · " + entry.label
    else status.textContent = tiles.size + " variations. Showing the original."
    update()
    preview()
  }

  function clear() {
    tiles.clear()
    grid.replaceChildren()
    grid.hidden = true
    batch = active = undefined
  }

  function setframe(next, version) {
    if (frame?.id === next?.id && revision === version) return
    if (request) request.abort()
    request = undefined
    clear()
    frame = next
    revision = version
    status.textContent = ""
    panel.hidden = true
    toggle.setAttribute("aria-expanded","false")
    update()
  }

  toggle.onclick = () => {
    stop()
    panel.hidden = !panel.hidden
    toggle.setAttribute("aria-expanded",String(!panel.hidden))
    preview()
  }

  generate.onclick = async () => {
    const selected = frame
    const current = new AbortController()
    request = current
    clear()
    stop()
    update()
    preview()
    status.textContent = "Generating variations..."
    try {
      const [result,base,image,view] = await Promise.all([
        post("/api/variations",{id:selected.id,revision,count:Number(count.value)},current.signal),
        station(selected),source(selected),engine()
      ])
      if (request !== current) return
      status.textContent = "Comparing shapes and outlines..."
      const entries = result.variants.map(variant => ({
        ...variant,geometry:{layers:{...base.layers,...variant.layers}}
      }))
      const {ranked,improved} = await rankvariants(entries,selected,image,base,view,current.signal)
      if (request !== current) return
      batch = result.batch
      const items = document.createDocumentFragment()
      ranked.forEach((entry,index) => {
        const name = "Variation " + (index + 1)
        const tile = document.createElement("button")
        tile.className = "varianttile"
        tile.setAttribute("aria-pressed","false")
        const text = document.createElement("span")
        text.textContent = entry.objects.toLocaleString() + " objects"
        const heading = document.createElement("strong")
        heading.textContent = index === 0 ? "Closest match" : name
        entry.name = name
        tile.title = name + " · " + entry.label
        tile.append(entry.canvas,heading,text)
        tile.onclick = () => choose(entry)
        tiles.set(tile,entry)
        items.append(tile)
      })
      grid.append(items)
      grid.hidden = !tiles.size
      const copies = selected.copies || 1
      $("variantcopies").textContent = copies > 1 ? "Applies to all " + copies + " copies of this sprite." : "Replaces this sprite in the gallery."
      if (improved) choose(ranked[0])
      else if (ranked.length) status.textContent = "The current sprite scored closest. Select a variation to compare."
      else status.textContent = "No distinct shapes fit the remaining object budget."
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
    if (!canapply()) {
      status.textContent = "Wait for your review edits to save before using a variation."
      return
    }
    const id = frame.id
    applying = true
    const controls = [...document.querySelectorAll(".mast,.library,.titlebar,.toolstrip,.feedback,.varianttoolbar,.variantgrid")]
    for (const control of controls) control.inert = true
    update()
    status.textContent = "Saving the variation..."
    try {
      const result = await post("/api/variations/select",{id,revision,batch,variation:active.id})
      refresh(id,result)
    } catch (error) {
      applying = false
      for (const control of controls) control.inert = false
      status.textContent = error.message
      update()
    }
  }
  return {setframe,active:() => panel.hidden ? undefined : active,busy:() => applying}
}
