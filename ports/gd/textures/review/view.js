const padding = 12
const midpoint = (a,b) => ({x:(a.x+b.x)/2,y:(a.y+b.y)/2})
const distance = (a,b) => Math.hypot(a.x-b.x,a.y-b.y)

export function bindview({comparison,zoom,canvases,frame,paint,stop}) {
  const custom = zoom.querySelector(".zoomcustom")
  const pointers = new Map()
  let factor, x = 0, y = 0, pending = 0

  function schedule() {
    if (pending) return
    pending = requestAnimationFrame(() => {
      pending = 0
      paint()
    })
  }

  function fitted(canvas) {
    const item = frame()
    if (!item) return 1
    const {width,height} = canvas.getBoundingClientRect()
    return Math.max(.001,Math.min((width-padding*2)/item.width,(height-padding*2)/item.height))
  }

  function options(canvas) {
    const item = frame()
    const {width,height} = canvas.getBoundingClientRect()
    const scale = factor || fitted(canvas)
    const extent = (view,image) => (view+image)/2-Math.min(view,image,padding*2)
    const limitx = extent(width,scale*item.width)
    const limity = extent(height,scale*item.height)
    return {zoom:factor,padding,
      panx:Math.max(-limitx,Math.min(limitx,x)),
      pany:Math.max(-limity,Math.min(limity,y))}
  }

  function setmanual(canvas,value,from,to=from) {
    const {left,top,width,height} = canvas.getBoundingClientRect()
    const current = options(canvas)
    const fit = fitted(canvas)
    const lower = Math.min(fit,.25)
    const upper = Math.max(32,fit*3)
    const next = Math.max(lower,Math.min(upper,value))
    const ratio = next/(factor || fit)
    const cx = left+width/2, cy = top+height/2
    x = to.x-cx + (current.panx-from.x+cx)*ratio
    y = to.y-cy + (current.pany-from.y+cy)*ratio
    factor = next
    constrain(canvas)
    const label = Math.round(next*100)+"%"
    if (custom.textContent !== label || zoom.value !== "manual") {
      custom.textContent = label
      zoom.value = "manual"
      window.updateoptions?.()
    }
    schedule()
  }

  function move(canvas,dx,dy) {
    x += dx
    y += dy
    constrain(canvas)
    schedule()
  }

  function constrain(canvas) {
    const {panx,pany} = options(canvas)
    x = panx
    y = pany
  }

  function preset() {
    factor = zoom.value === "fit" ? undefined : Number(zoom.value)
    x = y = 0
    schedule()
  }

  function reset() {
    zoom.value = "fit"
    window.updateoptions?.()
    preset()
  }

  zoom.addEventListener("change",preset)

  /*//////////////////////////////////////////////////////////////////////*/

  for (const canvas of canvases) {
    canvas.addEventListener("wheel",event => {
      if (!frame() || !event.deltaY) return
      event.preventDefault()
      stop()
      const units = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? canvas.clientHeight : 1
      const amount = Math.max(-.8,Math.min(.8,-event.deltaY*units*.0025))
      setmanual(canvas,(factor || fitted(canvas))*Math.exp(amount),{x:event.clientX,y:event.clientY})
    },{passive:false})
    canvas.addEventListener("pointerdown",event => {
      if (!frame() || event.button !== 0 || pointers.size >= 2 ||
          [...pointers.values()].some(point => point.canvas !== canvas)) return
      stop()
      if (event.pointerType === "mouse") canvas.focus({preventScroll:true})
      canvas.setPointerCapture(event.pointerId)
      pointers.set(event.pointerId,{x:event.clientX,y:event.clientY,canvas})
      comparison.classList.add("dragging")
    })
    canvas.addEventListener("pointermove",event => {
      const previous = pointers.get(event.pointerId)
      if (!previous || !frame()) return
      const point = {x:event.clientX,y:event.clientY,canvas}
      pointers.set(event.pointerId,point)
      if (pointers.size === 1) {
        move(canvas,point.x-previous.x,point.y-previous.y)
        return
      }
      const other = [...pointers.values()].find(item => item !== point)
      const start = distance(previous,other), end = distance(point,other)
      if (!start || !end) return
      setmanual(canvas,(factor || fitted(canvas))*end/start,midpoint(previous,other),midpoint(point,other))
    })
    const release = event => {
      pointers.delete(event.pointerId)
      comparison.classList.toggle("dragging",pointers.size > 0)
    }
    canvas.addEventListener("lostpointercapture",release)
    canvas.addEventListener("pointercancel",release)
    canvas.addEventListener("dblclick",reset)
    canvas.addEventListener("keydown",event => {
      if (!frame() || event.altKey || event.ctrlKey || event.metaKey) return
      const step = event.shiftKey ? 64 : 24
      const direction = {ArrowLeft:[step,0],ArrowRight:[-step,0],ArrowUp:[0,step],ArrowDown:[0,-step]}[event.key]
      if (direction) move(canvas,...direction)
      else if (event.key === "Home") reset()
      else if (["-","=","+"].includes(event.key)) {
        const bounds = canvas.getBoundingClientRect()
        const center = {x:bounds.left+bounds.width/2,y:bounds.top+bounds.height/2}
        setmanual(canvas,(factor || fitted(canvas))*(event.key === "-" ? .8 : 1.25),center)
      } else return
      stop()
      event.preventDefault()
    })
  }
  return {options,resetpan:() => {x = y = 0}}
}
