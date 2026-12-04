export const verdicts = {perfect:"Perfect",recheck:"Needs rechecking"}

function verdicttags(item) {
  return item.tags.filter(tag => !Object.values(verdicts).includes(tag))
}

export function reviews(initial, changed, endpoint="api/issues") {
  const records = new Map(Object.entries(initial))
  const pending = new Map()
  const running = new Set()
  const errors = new Map()
  const timers = new Map()
  const blank = () => ({tags:[],note:"",revision:0})

  function get(id) {
    return pending.get(id) || records.get(id) || blank()
  }
  function active(id) {
    const item = get(id)
    return item.tags.length > 0 || item.note.trim().length > 0
  }
  function verdict(id) {
    const item = get(id)
    if (item.tags.includes(verdicts.recheck)) return "recheck"
    if (item.tags.includes(verdicts.perfect)) return "perfect"
    return active(id) ? "flagged" : ""
  }
  function setverdict(id,state) {
    const tags = verdicttags(get(id))
    if (verdict(id) !== state) tags.push(verdicts[state])
    update(id,{tags})
  }
  function toggleissue(id,tag) {
    const existing = verdicttags(get(id))
    const tags = existing.includes(tag) ? existing.filter(value => value !== tag) : [...existing,tag]
    update(id,{tags})
  }
  function entry(id) {
    const item = get(id)
    return {id,tags:verdicttags(item),note:item.note,status:verdict(id)}
  }
  function status(id) {
    if (errors.has(id)) return errors.get(id)
    if (pending.has(id)) return "Saving..."
    return records.get(id)?.revision ? "Saved" : ""
  }
  async function save(id) {
    clearTimeout(timers.get(id))
    if (running.has(id) || !pending.has(id) || errors.get(id)?.startsWith("Changed in another tab")) return
    running.add(id)
    errors.delete(id)
    const item = pending.get(id)
    try {
      const response = await fetch(endpoint, {method:"PUT",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...item,id,revision:records.get(id)?.revision || 0})})
      if (response.status === 409) {
        const current = await response.json()
        records.set(id,current)
        errors.set(id,"Changed in another tab. Load its review or keep your edits.")
        return
      }
      if (!response.ok) throw new Error("Save failed. Retry to keep your edits.")
      records.set(id,await response.json())
      if (pending.get(id) === item) pending.delete(id)
    } catch (error) {
      errors.set(id,"Save failed. Retry to keep your edits.")
    } finally {
      running.delete(id)
      changed()
      if (pending.has(id) && !errors.has(id)) void save(id)
    }
  }
  function update(id,patch,delay=0) {
    pending.set(id,{...get(id),...patch})
    clearTimeout(timers.get(id))
    timers.set(id,setTimeout(() => save(id),delay))
    changed()
  }
  function resolve(id,keep) {
    errors.delete(id)
    if (keep) void save(id)
    else pending.delete(id)
    changed()
  }
  window.addEventListener("beforeunload",event => {
    if (pending.size) {event.preventDefault(); event.returnValue = ""}
  })
  function accept(item) {
    records.set(item.id,item)
    errors.delete(item.id)
  }
  return {get,active,status,verdict,setverdict,toggleissue,entry,update,resolve,accept,dirty:() => pending.size}
}
