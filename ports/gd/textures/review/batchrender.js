export function batchrenderer(pages) {
  const canvas = document.createElement("canvas")
  let gl, program, tint, buffer, textures
  function initialize() {
    gl = canvas.getContext("webgl",{alpha:true,antialias:false,premultipliedAlpha:true})
    if (!gl || gl.isContextLost()) return false
    program = gl.createProgram()
    const sources = [
      [gl.VERTEX_SHADER,`attribute vec2 pos, uv;
        varying highp vec2 texcoord;
        void main(){ gl_Position=vec4(pos,0.0,1.0); texcoord=uv; }`],
      [gl.FRAGMENT_SHADER,`precision highp float;
        uniform sampler2D image;
        uniform vec4 tint;
        varying highp vec2 texcoord;
        void main(){ vec4 p=texture2D(image,texcoord); p.rgb*=tint.rgb*tint.a; p.a*=tint.a; gl_FragColor=p; }`]
    ]
    for (const [type,code] of sources) {
      const shader = gl.createShader(type)
      gl.shaderSource(shader,code)
      gl.compileShader(shader)
      gl.attachShader(program,shader)
      gl.deleteShader(shader)
    }
    gl.linkProgram(program)
    if (!gl.getProgramParameter(program,gl.LINK_STATUS)) return false
    gl.useProgram(program)
    buffer = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER,buffer)
    for (const [name,offset] of [["pos",0],["uv",8]]) {
      const loc = gl.getAttribLocation(program,name)
      gl.enableVertexAttribArray(loc)
      gl.vertexAttribPointer(loc,2,gl.FLOAT,false,16,offset)
    }
    tint = gl.getUniformLocation(program,"tint")
    gl.uniform1i(gl.getUniformLocation(program,"image"),0)
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true)
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL,gl.NONE)
    gl.enable(gl.BLEND)
    textures = new Map()
    return true
  }
  canvas.addEventListener("webglcontextlost",event => {
    event.preventDefault()
    textures = undefined
  })

  function bind(page,filter) {
    let item = textures.get(page)
    if (!item) {
      item = gl.createTexture()
      gl.bindTexture(gl.TEXTURE_2D,item)
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE)
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE)
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,pages[page])
      textures.set(page,item)
    } else gl.bindTexture(gl.TEXTURE_2D,item)
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,filter)
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,filter)
  }

  /*//////////////////////////////////////////////////////////////////////*/

  return function draw(context,objects) {
    if (!textures && !initialize()) return false
    const {width,height} = context.canvas
    if (canvas.width !== width) canvas.width = width
    if (canvas.height !== height) canvas.height = height
    gl.viewport(0,0,width,height)
    gl.clearColor(0,0,0,0)
    gl.clear(gl.COLOR_BUFFER_BIT)
    const draws = objects.flatMap((obj,index) => obj.asset.mesh.map((sprite,i) =>
      ({obj,sprite,index,order:obj.asset.meshorder?.[i]?.order ?? i})))
    draws.sort((a,b) => a.obj.zlayer-b.obj.zlayer || (a.sprite.batch || 0)-(b.sprite.batch || 0) ||
      a.index-b.index || a.order-b.order)
    const vertices = new Float32Array(draws.length*24)
    const transform = context.getTransform()
    const next = [0,1,3,3,1,2]
    const runs = []
    let run, cursor = 0
    for (const {obj,sprite} of draws) {
      const color = window.spritetint(obj,sprite)
      const filter = sprite.sampler === "nearest" ? gl.NEAREST : gl.LINEAR
      const src = sprite.blendSource ?? gl.ONE
      const dst = sprite.blendDestination ?? gl.ONE_MINUS_SRC_ALPHA
      if (!run || run.page !== sprite.page || run.filter !== filter || run.src !== src || run.dst !== dst ||
          color.some((v,i) => v !== run.color[i])) {
        run = {page:sprite.page,filter,src,dst,color,start:cursor/4,count:0}
        runs.push(run)
      }
      window.preparecanvascandidate(obj)
      for (const i of next) {
        const [vx,vy] = sprite.vertices[i]
        const x = (vx-obj.asset.centrex)*obj.width/obj.asset.naturalwidth
        const y = -(vy-obj.asset.centrey)*obj.height/obj.asset.naturalheight
        const px = obj.x+obj.matrix00*x+obj.matrix01*y
        const py = obj.y+obj.matrix10*x+obj.matrix11*y
        vertices[cursor++] = (transform.a*px+transform.c*py+transform.e)*2/width-1
        vertices[cursor++] = 1-(transform.b*px+transform.d*py+transform.f)*2/height
        vertices[cursor++] = sprite.uv[i][0]
        vertices[cursor++] = sprite.uv[i][1]
      }
      run.count += 6
    }
    gl.bufferData(gl.ARRAY_BUFFER,vertices,gl.STREAM_DRAW)
    for (const {page,filter,src,dst,color,start,count} of runs) {
      bind(page,filter)
      gl.blendFunc(src,dst)
      gl.uniform4fv(tint,color)
      gl.drawArrays(gl.TRIANGLES,start,count)
    }
    context.save()
    context.resetTransform()
    context.globalCompositeOperation = "copy"
    context.drawImage(canvas,0,0)
    context.restore()
    return true
  }
}
