export const matchversion = 1

const menuviewport = {width:569, height:320, centerx:284.5, centery:206}

/*//////////////////////////////////////////////////////////////////////*/

function dimension(value) {
  return Number.isFinite(value) && value > 0
}

function normalizeangle(angle) {
  if (angle >= -180 && angle < 180) return angle
  return ((angle % 360) + 540) % 360 - 180
}

function normalizereference(reference) {
  if (!reference || typeof reference.name !== "string" || !reference.name.trim() ||
      !Number.isSafeInteger(reference.width) || !dimension(reference.width) ||
      !Number.isSafeInteger(reference.height) || !dimension(reference.height)) {
    throw new Error("Invalid reference image")
  }
  const info = {name:reference.name, width:reference.width, height:reference.height}
  if (reference.crop !== undefined) {
    const {x,y,width,height} = reference.crop || {}
    if (![x,y,width,height].every(Number.isFinite) ||
        x < 0 || y < 0 || width <= 0 || height <= 0 ||
        x+width > info.width || y+height > info.height) {
      throw new Error("Invalid GD viewport crop")
    }
    info.crop = {x,y,width,height}
  }
  return info
}

function normalizeplacement(place, frames) {
  if (!place || typeof place.key !== "string" || !place.key.trim() ||
      typeof place.sprite !== "string" || !frames.has(place.sprite)) {
    throw new Error("Invalid sprite placement")
  }
  const {key, sprite, x, y, width, height, angle, label="", opacity=1, visible=true} = place
  if (![x, y, angle, opacity].every(Number.isFinite) ||
      !dimension(width) || !dimension(height) || opacity < 0 || opacity > 1 ||
      typeof visible !== "boolean" || typeof label !== "string" || label.length > 100) {
    throw new Error("Invalid transform for " + sprite)
  }
  return {key, sprite, label, x, y, width, height, angle:normalizeangle(angle), opacity, visible}
}

export function normalizeproject(input, frames) {
  if (!input || input.version !== matchversion || !Array.isArray(input.placements)) {
    throw new Error("Unsupported sprite match project")
  }
  const reference = normalizereference(input.reference)
  const keys = new Set()
  const placements = input.placements.map(item => {
    const place = normalizeplacement(item,frames)
    if (keys.has(place.key)) throw new Error("Duplicate placement " + place.key)
    keys.add(place.key)
    return place
  })
  return {version:matchversion, reference, placements}
}

/*//////////////////////////////////////////////////////////////////////*/

function rotate(x,y,angle) {
  const radians = angle * (Math.PI / 180)
  const sine = Math.sin(radians)
  const cosine = Math.cos(radians)
  return {x:x*cosine - y*sine, y:x*sine + y*cosine}
}

export function screenpoint(place,localx,localy) {
  const point = rotate(localx,localy,place.angle)
  return {x:place.x + point.x, y:place.y + point.y}
}

export function contains(place,x,y) {
  const point = rotate(x-place.x,y-place.y,-place.angle)
  return Math.abs(point.x) <= place.width/2 && Math.abs(point.y) <= place.height/2
}

export function handles(place,zoom) {
  return {
    scale:screenpoint(place,place.width/2,place.height/2),
    rotate:screenpoint(place,0,-place.height/2-24/zoom)
  }
}

export function worldplacement(place,reference,viewport=menuviewport) {
  const crop = reference.crop || {x:0,y:0,width:reference.width,height:reference.height}
  const scalex = viewport.width/crop.width
  const scaley = viewport.height/crop.height
  return {
    x:viewport.centerx + (place.x-crop.x-crop.width/2)*scalex,
    y:viewport.centery - (place.y-crop.y-crop.height/2)*scaley,
    width:place.width*scalex,
    height:place.height*scaley,
    angle:place.angle
  }
}
