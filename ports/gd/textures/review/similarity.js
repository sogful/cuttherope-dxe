function measure(canvas, reference) {
  const {width,height} = canvas
  const data = canvas.getContext("2d").getImageData(0,0,width,height).data
  const signals = new Float32Array(width * height * 5)
  const bins = 32
  const signature = new Float32Array(bins*bins*4)
  const hits = new Uint16Array(bins*bins)
  let loss = 0, weight = 0
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const p = y*width + x
      const i = p*5
      const j = p*4
      const a = data[j+3]
      const bin = Math.floor(y*bins/height)*bins + Math.floor(x*bins/width)
      signals[i+3] = a
      hits[bin]++
      for (let c = 0; c < 3; c++) signals[i+c] = data[j+c]*a/255
      signals[i+4] = .2126*signals[i] + .7152*signals[i+1] + .0722*signals[i+2] + 112*(1-a/255)
      for (let c = 0; c < 4; c++) signature[bin*4+c] += signals[i+c]
      if (!reference) continue
      const ref = reference.signals
      const alpha = a - ref[i+3]
      let color = 0, edges = 0
      for (let c = 0; c < 3; c++) {
        const black = signals[i+c] - ref[i+c]
        color += Math.abs(black) + Math.abs(black-alpha)
      }
      const dx = x ? i-5 : i
      const dy = y ? i-width*5 : i
      for (let c = 3; c <= 4; c++) {
        const difference = signals[i+c] - ref[i+c]
        edges += Math.abs(difference - signals[dx+c] + ref[dx+c])
        edges += Math.abs(difference - signals[dy+c] + ref[dy+c])
      }
      const importance = 1 + Math.min(2,(Math.abs(ref[i+4]-ref[dx+4]) + Math.abs(ref[i+4]-ref[dy+4]))/50)
      loss += importance * (color/6 + .25*Math.abs(alpha) + .50*edges)
      if (a || ref[i+3]) weight += importance
    }
  }
  for (let i = 0; i < signature.length; i++) signature[i] /= hits[i>>2] || 1
  return {signals:reference ? null : signals,signature,loss:loss/Math.max(weight,1)}
}

function similar(a,b) {
  let difference = 0, area = 0
  for (let i = 0; i < a.length; i += 4) {
    if (a[i+3] || b[i+3]) area++
    for (let c = 0; c < 4; c++) difference += Math.abs(a[i+c] - b[i+c])
  }
  return difference < .6 * 4 * Math.max(area,1)
}

/*//////////////////////////////////////////////////////////////////////*/

export async function rankvariants(entries,frame,image,base,view,signal) {
  const scale = Math.min(2,160/Math.max(frame.width,frame.height))
  const size = {width:Math.ceil(frame.width*scale)+4,height:Math.ceil(frame.height*scale)+4}
  const options = {zoom:scale,size}
  const source = document.createElement("canvas")
  view.drawsource(source,frame,image,options)
  const reference = measure(source)
  view.draw(source,frame,base,options)
  const original = measure(source,reference).loss
  let start = performance.now()
  for (const entry of entries) {
    signal.throwIfAborted()
    const canvas = document.createElement("canvas")
    view.draw(canvas,frame,entry.geometry,options)
    const {signature,loss} = measure(canvas,reference)
    Object.assign(entry,{canvas,signature,loss})
    if (performance.now()-start > 28) {
      await new Promise(resolve => setTimeout(resolve,0))
      start = performance.now()
    }
  }
  entries.sort((a,b) => a.loss-b.loss || a.objects-b.objects)
  const best = entries[0]?.loss ?? 0
  const cutoff = Math.max(15,best*3,Math.min(best+22,original*1.4))
  const unique = []
  for (const entry of entries) {
    if (entry.loss > cutoff) break
    if (unique.some(other => similar(entry.signature,other.signature) && other.objects <= entry.objects*1.2)) continue
    unique.push(entry)
  }
  return {ranked:unique,improved:!!unique.length && best < original}
}
