function measure(canvas, reference) {
  const {width,height} = canvas
  const data = canvas.getContext("2d").getImageData(0,0,width,height).data
  const signals = new Float32Array(width * height * 5)
  const pixels = new Uint32Array(data.buffer,data.byteOffset,data.byteLength/4)
  let loss = 0, weight = 0, pigmentloss = 0, pigmentweight = 0
  let hash = 2166136261
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const p = y*width + x
      const i = p*5
      const j = p*4
      const a = data[j+3]
      signals[i+3] = a
      for (let c = 0; c < 3; c++) signals[i+c] = data[j+c]*a/255
      signals[i+4] = .2126*signals[i] + .7152*signals[i+1] + .0722*signals[i+2] + 112*(1-a/255)
      if (!reference) continue
      hash = Math.imul(hash ^ pixels[p],16777619)
      const ref = reference.signals
      const alpha = a - ref[i+3]
      let color = 0, edges = 0
      for (let c = 0; c < 3; c++) {
        const black = signals[i+c] - ref[i+c]
        color += Math.abs(black) + Math.abs(black-alpha)
      }
      const chroma = Math.max(ref[i],ref[i+1],ref[i+2]) - Math.min(ref[i],ref[i+1],ref[i+2])
      const pigment = Math.min(1,chroma/80)
      const redgreen = signals[i]-signals[i+1] - (ref[i]-ref[i+1])
      const bluegreen = signals[i+2]-signals[i+1] - (ref[i+2]-ref[i+1])
      pigmentloss += pigment * (Math.abs(redgreen)+Math.abs(bluegreen)) / 2
      pigmentweight += pigment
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
  const score = loss/Math.max(weight,1) + .55*pigmentloss/Math.max(pigmentweight,weight*.02,1)
  return {signals:reference ? null : signals,pixels,hash,loss:score}
}

/*//////////////////////////////////////////////////////////////////////*/

function yieldinput() {
  if (globalThis.scheduler?.yield) return globalThis.scheduler.yield()
  return new Promise(resolve => {
    const channel = new MessageChannel()
    channel.port1.onmessage = () => {
      channel.port1.close()
      channel.port2.close()
      resolve()
    }
    channel.port2.postMessage(0)
  })
}

export async function rankvariants(entries,frame,image,base,view,signal,target=entries.length,refill) {
  const scale = Math.min(2,160/Math.max(frame.width,frame.height))
  const size = {width:Math.ceil(frame.width*scale)+4,height:Math.ceil(frame.height*scale)+4}
  const options = {zoom:scale,size}
  const source = document.createElement("canvas")
  view.drawsource(source,frame,image,options)
  const reference = measure(source)
  view.draw(source,frame,base,options)
  const original = measure(source,reference).loss
  const seen = new Map()
  const distinct = []
  let start = performance.now()
  let ranked = []
  for (let round = 0; round < 3; round++) {
    for (const entry of entries) {
      signal.throwIfAborted()
      const canvas = document.createElement("canvas")
      view.draw(canvas,frame,entry.geometry,options)
      const {pixels,hash,loss} = measure(canvas,reference)
      const samehash = seen.get(hash) || []
      const match = samehash.find(item => pixels.every((value,i) => value === item.pixels[i]))
      if (match) {
        if (entry.objects < match.entry.objects) Object.assign(match.entry,entry)
      } else {
        Object.assign(entry,{canvas,loss})
        samehash.push({pixels,entry})
        seen.set(hash,samehash)
        distinct.push(entry)
      }
      if (performance.now()-start > 28) {
        await yieldinput()
        start = performance.now()
      }
    }
    distinct.sort((a,b) => a.loss-b.loss || a.objects-b.objects)
    const best = distinct[0]?.loss ?? 0
    const cutoff = Math.max(15,best*3,Math.min(best+22,original*1.4))
    ranked = distinct.filter(entry => entry.loss <= cutoff).slice(0,target)
    if (ranked.length === target || round === 2 || !refill) break
    entries = await refill(target-ranked.length)
    if (!entries.length) break
  }
  return {ranked,improved:!!ranked.length && ranked[0].loss < original}
}
