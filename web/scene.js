import {renderer} from './surface.js'
import {$,dia,point,tone,esc} from './icons.js'

const canvas=$('solid'), scene=$('scene'), overlay=$('overlay')
const defaults={az:.50,el:.79,z:1,x:0,y:0}
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x))
const clampZoom=z=>clamp(z,.48,7)
const reduced=window.matchMedia('(prefers-reduced-motion: reduce)')
const pointers=new Map()
let camera={...defaults}, data, active, draw, choose, frame
let cut=false, mode='changes', split=0, anim=0, dragging=false
let marks=[]
const dpr=()=>Math.min(dragging?1:1.6,window.devicePixelRatio)

export function clearScene(text=''){
  data=null
  cancelAnimationFrame(anim)
  canvas.hidden=true
  $('message').textContent=text
  $('message').hidden=!text
  for(const id of ['overlay','markers','scale','axes']) $(id).replaceChildren()
  $('divider').hidden=true
  $('desk').classList.add('empty')
}

export function showScene(result,select){
  clearScene()
  if(!result?.original)return clearScene(result?.reason)
  data=result
  choose=select
  active=data.findings[0]
  camera={...defaults}
  cut=false
  canvas.hidden=false
  $('desk').classList.remove('empty')
  $('markers').replaceChildren()
  marks=data.findings.map(f=>{
    const button=document.createElement('button')
    button.className='mark '+tone(f)
    button.setAttribute('aria-label','Inspect '+f.id)
    const dimensions=!f.before&&!f.after?'Missing '+dia(f.expected):
      f.before && f.after && dia(f.before)===dia(f.after)?
      (f.before.x_mm!==f.after.x_mm||f.before.y_mm!==f.after.y_mm?'Position':dia(f.after)):
      dia(f.before)+' → '+dia(f.after)
    button.innerHTML=`<b>${esc(f.id)}</b> ${dimensions}`
    button.onclick=()=>choose(f)
    $('markers').append(button)
    return button
  })
  view('changes')
}

export function target(f){
  active=f
  view('changes')
  moveTo({az:cut?.12:.4,el:cut?.42:.89,z:1.75,x:point(f).x_mm*.76,y:point(f).y_mm*.76})
}

function view(next,fraction=0){
  mode=next
  split=mode==='A'?0:mode==='wipe'?fraction:1
  $('scrub').value=split*100
  for(const b of $('modes').children)b.setAttribute('aria-pressed',String(b.dataset.mode===mode))
  paint()
}

function paint(){
  if(!data||frame)return
  frame=requestAnimationFrame(()=>{
    frame=null
    if(!data)return
    try{ render() }catch(error){
      console.error(error)
      clearScene(error.message)
    }
  })
}

function render(){
  const a=data.original,b=data.revised
  const {az,el,x,y,z}=camera
  const c=Math.cos(az),s=Math.sin(az),e=Math.sin(el),v=Math.cos(el)
  const w=scene.clientWidth,h=scene.clientHeight,ratio=dpr()
  if(!w||!h)return
  const span=a.family==='flange'?a.width_mm:Math.hypot(a.width_mm,a.length_mm)
  const height=a.family==='flange'?a.length_mm:Math.abs(s)*a.width_mm+Math.abs(c)*a.length_mm
  const zoom=Math.min(w*(w<550?.89:.78)/span,h*.84/(height*e+a.thickness_mm*v))*z
  const project=(u,t,height=a.thickness_mm)=>{
    const dx=u-x,dy=t-y
    return [w/2+(c*dx+s*dy)*zoom,h/2-((-s*dx+c*dy)*e+(height-a.thickness_mm/2)*v)*zoom]
  }
  const section=cut && active?point(active).y_mm:null
  if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(h*ratio)){
    canvas.width=Math.round(w*ratio)
    canvas.height=Math.round(h*ratio)
  }
  draw??=renderer(canvas)
  draw({a,b,az,el,x,y,zoom,split,section,dpr:ratio})
  $('divider').hidden=mode!=='wipe'
  $('divider').style.left=100*split+'%'
  $('tools').querySelector('[data-tool=section]').setAttribute('aria-pressed',String(cut))
  $('tools').querySelector('[data-tool=section]').disabled=!active
  $('tools').querySelector('[data-tool=fit]').disabled=!active
  const scale=[.01,.05,.1,.5,1,2,5,10,20,50,100,200,500,1000].filter(t=>zoom*t<90).pop()
  $('scale').innerHTML=scale?`<div style="width:${scale*zoom}px"></div>${scale} mm`:''
  $('axes').innerHTML=[[c,s*e,'X','#c84b30'],[s,-c*e,'Y','#12836d'],[0,-v,'Z','#446daa']].map(([dx,dy,name,color])=>{
    const u=Number(dx),t=Number(dy)
    return Math.hypot(u,t)<.1?'':`<path d="M0 0 L${30*u} ${30*t}" stroke="${color}" stroke-width="1.8"/><text fill="${color}" x="${40*u}" y="${40*t+4}" text-anchor="middle">${name}</text>`
  }).join('')+'<circle r="3" fill="#47515d"/>'
  const shapes=[],taken=[]
  const apertures=b.holes.map(h=>[...project(h.x_mm,h.y_mm),zoom*h.diameter_mm/2])
  const selectedIndex=data.findings.indexOf(active)
  const order=selectedIndex<0
    ? marks.keys()
    : [selectedIndex,...Array.from(marks.keys()).filter(i=>i!==selectedIndex)]
  for(const i of order){
    const f=data.findings[i],mark=marks[i],p=point(f),selected=f===active
    if(mode!=='changes'||(cut&&!selected)){
      mark.hidden=true
      continue
    }
    const ink=tone(f)==='good'?'#007e6c':tone(f)==='query'?'#966213':'#e43d1c'
    for(const [circle,old] of [[f.after??(!f.before?f.expected:null),false],[f.before,true]]){
      if(!circle)continue
      let path=''
      for(let k=0;k<=100;k++){
        const angle=k*Math.PI/50,r=circle.diameter_mm/2
        const t=circle.y_mm+Math.sin(angle)*r
        if(cut&&t<section-.0001)continue
        const pos=project(circle.x_mm+Math.cos(angle)*r,t)
        path+=(path?'L':'M')+pos.join(' ')
      }
      const fill=old||cut?'none':ink+'20'
      shapes.push(`<path d="${path}" fill="${fill}" stroke="${old?'#fff':ink}" stroke-width="${old?1.7:selected?3:2}" stroke-dasharray="${old?'4 3':'none'}"/>`)
    }
    const [cx,cy]=project(p.x_mm,p.y_mm)
    if(cx<0||cx>w||cy<0||cy>h){
      mark.hidden=true
      continue
    }
    mark.hidden=false
    mark.setAttribute('aria-pressed',String(selected))
    const mw=mark.offsetWidth,mh=mark.offsetHeight
    const dir=cx>w/2+1?1:-1
    const r=p.diameter_mm*zoom*.5
    let left,top
    // Prefer leaders above each rim. Keep labels clear of every measured aperture.
    const free=(l,t)=>!taken.some(([a,b,bw])=>l<a+bw+6&&a<l+mw+6&&Math.abs(b-t)<mh+6)
      &&!apertures.some(([u,v,rad])=>Math.abs(l+mw/2-u)<mw/2+rad+5&&Math.abs(t+mh/2-v)<mh/2+rad*e+5)
    const gap=w<550?46:110
    const vertical=w<550?44:87
    let fallback
    for(const [dx,dy] of [[1,-1],[1.6,-1],[1,-1.9],[1,1],[0,-1],[-1,-1],[-1,1],[0,1]]){
      const l=clamp(cx+dir*dx*(r+gap)-mw/2,8,w-mw-8)
      const t=clamp(cy+dy*(e*r+vertical)-mh/2,8,h-mh-8)
      fallback??=[l,t]
      if(free(l,t)){left=l;top=t;break}
    }
    if(left===undefined&&selected&&fallback)[left,top]=fallback
    if(left===undefined){mark.hidden=true;continue}
    taken.push([left,top,mw])
    mark.style.transform=`translate(${Math.round(left)}px,${Math.round(top)}px)`
    const tx=left+mw/2,ty=top+mh/2
    const angle=Math.atan2((ty-cy)/e,tx-cx)
    const px=cx+Math.cos(angle)*r,py=cy+Math.sin(angle)*r*e
    shapes.push(`<path d="M${px} ${py} L${tx} ${ty+(py>ty?20:-20)} V${ty}" stroke="${ink}" fill="none" stroke-width="1.5"/><circle cx="${px}" cy="${py}" r="3.5" fill="${ink}" stroke="white"/>`)
  }
  overlay.innerHTML=shapes.join('')
}

function moveTo(next){
  cancelAnimationFrame(anim)
  const from={...camera},start=performance.now()
  const tick=time=>{
    const t=reduced.matches?1:clamp((time-start)/350,0,1)
    for(const k in next)camera[k]=from[k]+(next[k]-from[k])*(t*t*(3-2*t))
    paint()
    if(t<1)anim=requestAnimationFrame(tick)
  }
  anim=requestAnimationFrame(tick)
}
function tool(name){
  if(!data)return
  if(name==='section'&&active){
    cut=!cut
    if(cut){target(active);return}
    name='reset'
  }
  if(name==='fit'&&active)return target(active)
  if(['reset','top'].includes(name)){
    cut=false
    moveTo(name==='reset'?defaults:{...defaults,az:0,el:Math.PI/2})
  }else moveTo({z:clampZoom(camera.z*(name==='plus'?1.25:.8))})
}
$('tools').onclick=e=>{const el=e.target.closest('button');if(el)tool(el.dataset.tool)}
$('modes').onclick=e=>{const el=e.target.closest('button');if(el)view(el.dataset.mode)}
$('scrub').oninput=e=>view('wipe',Number(e.target.value)/100)
function orbit(dx,dy){
  cancelAnimationFrame(anim)
  camera.az+=dx
  camera.el=clamp(camera.el+dy,.16,Math.PI/2)
  paint()
}
canvas.onkeydown=e=>{
  if(e.key.startsWith('Arrow')){
    e.preventDefault()
    orbit(e.key==='ArrowRight'?.12:e.key==='ArrowLeft'?-.12:0,e.key==='ArrowUp'?.1:e.key==='ArrowDown'?-.1:0)
  }
  if(['Home','+','=','-'].includes(e.key)){
    e.preventDefault()
    tool(e.key==='Home'?'reset':e.key==='-'?'minus':'plus')
  }
}
canvas.onwheel=e=>{
  e.preventDefault()
  cancelAnimationFrame(anim)
  camera.z=clampZoom(camera.z*Math.exp(-e.deltaY*.0018))
  paint()
}
canvas.onpointerdown=e=>{
  canvas.setPointerCapture(e.pointerId)
  pointers.set(e.pointerId,e)
  dragging=true
}
canvas.onpointermove=e=>{
  const prev=pointers.get(e.pointerId)
  if(!prev)return
  const other=[...pointers.values()].find(p=>p!==prev)
  if(other){
    const dist=p=>Math.max(1,Math.hypot(p.clientX-other.clientX,p.clientY-other.clientY))
    camera.z=clampZoom(camera.z*dist(e)/dist(prev))
    paint()
  }else orbit((prev.clientX-e.clientX)*.008,(e.clientY-prev.clientY)*.007)
  pointers.set(e.pointerId,e)
}
canvas.onlostpointercapture=e=>{
  pointers.delete(e.pointerId)
  dragging=pointers.size>0
  paint()
}
new ResizeObserver(paint).observe(scene)
