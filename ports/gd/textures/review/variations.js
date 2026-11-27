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

export function variationpanel({engine,station,preview,stop,canapply,refresh}) {
  const panel = $("variantpanel")
  const toggle = $("varianttoggle")
  const grid = $("variantgrid")
  const status = $("variantstatus")
  const generate = $("variantgenerate")
  const original = $("variantoriginal")
  const use = $("variantuse")
  const count = $("variantcount")
  const commit = $("variantcommit")
  const queued = new Set()
  const tiles = new Map()
  const drawn = new WeakSet()
  let frame, revision, request, batch, active, painting, applying = false

  function update() {
    const ready = !!batch && !request
    generate.disabled = !frame || !!request || applying
    count.disabled = generate.disabled
    original.hidden = !ready
    original.disabled = !active || applying
    commit.hidden = !ready
    use.disabled = !active || applying
  }

  async function drawtiles() {
    try {
      const view = await engine()
      let rendered = 0
      for (const tile of queued) {
        queued.delete(tile)
        if (!tiles.has(tile) || panel.hidden) continue
        const entry = tiles.get(tile)
        view.draw(tile.querySelector("canvas"),frame,entry.geometry,{zoom:"fit",padding:5})
        drawn.add(tile)
        if (++rendered === 3) break
      }
    } catch {
      queued.clear()
      status.textContent = "Could not render the variation previews."
    }
    painting = undefined
    if (queued.size) schedule()
  }

  function schedule() {
    if (!painting) painting = requestAnimationFrame(drawtiles)
  }

  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting || drawn.has(entry.target)) continue
      observer.unobserve(entry.target)
      queued.add(entry.target)
    }
    if (queued.size) schedule()
  },{root:grid})

  function choose(entry) {
    active = entry
    for (const [tile,candidate] of tiles) tile.setAttribute("aria-pressed",String(entry === candidate))
    if (entry) status.textContent = [entry.name + " selected.",entry.label].filter(Boolean).join(" ")
    else status.textContent = tiles.size + " variations. Showing the original."
    update()
    preview()
  }

  function clear() {
    observer.disconnect()
    queued.clear()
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
    if (!panel.hidden) {
      for (const tile of tiles.keys()) {
        if (!drawn.has(tile)) observer.observe(tile)
      }
    }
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
      const [result,base] = await Promise.all([
        post("/api/variations",{id:selected.id,revision,count:Number(count.value)},current.signal),
        station(selected)
      ])
      if (request !== current) return
      batch = result.batch
      const items = document.createDocumentFragment()
      result.variants.forEach((variant,index) => {
        const name = "Variation " + (index + 1)
        const tile = document.createElement("button")
        tile.className = "varianttile"
        tile.setAttribute("aria-pressed","false")
        const thumb = document.createElement("canvas")
        const text = document.createElement("span")
        text.textContent = name
        const entry = {...variant,name,geometry:{layers:{...base.layers,...variant.layers}}}
        if (variant.label) tile.title = variant.label
        tile.append(thumb,text)
        tile.onclick = () => choose(entry)
        tiles.set(tile,entry)
        items.append(tile)
      })
      grid.append(items)
      grid.hidden = !tiles.size
      for (const tile of tiles.keys()) observer.observe(tile)
      const copies = selected.copies || 1
      $("variantcopies").textContent = copies > 1 ? "Applies to all " + copies + " copies of this sprite." : "Replaces this sprite in the gallery."
      status.textContent = tiles.size ? tiles.size + " variations. Select one to compare." : "No distinct variations found."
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
