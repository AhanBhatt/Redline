import {$,esc,icon,dia,point,tone,number} from './icons.js'
import {clearScene,showScene,target} from './scene.js'

for(const node of document.querySelectorAll('i[data-icon]'))node.outerHTML=icon(node.getAttribute('data-icon'))
const dialog=$('modal')
const names={B:'As received',C:'Corrected',unclear:'Unclear request',flange:'Circular flange'}
const verbs={HOLD:'Draft correction',PASS:'Review & sign off',CLARIFY:'Request clarification',REVIEW:'Record review'}
const kinds={extra:'Unrequested',matched:'As requested',wrong:'Wrong value',missing:'Missing',unclear:'Unclear'}
const modes={rules:'Offline rules',hybrid:'Rules + local AI',ollama:'Local AI',regex:'Regex baseline'}
let row,selected,epoch=0,toastTimer,source='rules'
const date=s=>new Date(s).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})
const api=async(path,body=undefined)=>{
  const res=await fetch('/api/'+path,body===undefined?{}:{method:'POST',...(body instanceof FormData?{body}:{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})})
  const data=await res.json()
  if(!res.ok)throw Error(Array.isArray(data.detail)?data.detail.map(d=>d.loc.at(-1)+' · '+d.msg).join(' '):data.detail)
  return data
}
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))
const runPath=()=> 'runs/'+row.id
function notify(msg){
  clearTimeout(toastTimer)
  $('toast').hidden=false
  $('toast').textContent=msg
  toastTimer=setTimeout(()=>$('toast').hidden=true,3800)
}
function errorHandler(e){
  const text=e.message||'Connection interrupted. Check that Redline is running.'
  if(dialog.open)$('error').textContent=text
  else notify(text)
}
window.addEventListener('unhandledrejection',e=>{errorHandler(e.reason);e.preventDefault()})
function modal(title,body){
  dialog.innerHTML=`<div class="row"><h2 id="heading">${esc(title)}</h2><button id="close" title="Close" aria-label="Close">${icon('x',20)}</button></div>${body}<p role="alert" id="error"></p>`
  $('close').onclick=()=>dialog.close()
  if(!dialog.open)dialog.showModal()
  dialog.scrollTop=0
}
dialog.onclick=e=>{if(e.target===dialog && (e.clientX<dialog.getBoundingClientRect().left||e.clientX>dialog.getBoundingClientRect().right))dialog.close()}
function submit(fn){
  const form=dialog.querySelector('form')
  form.onsubmit=async e=>{
    e.preventDefault()
    const button=form.querySelector('button[type=submit]')
    button.disabled=true
    try{await fn(new FormData(form))}catch(err){errorHandler(err)}finally{button.disabled=false}
  }
}
function modeOptions(current){
  return `<label>Interpretation<select name="mode">${Object.keys(modes).map(k=>`<option value="${k}" ${k===current?'selected':''}>${modes[k]}</option>`).join('')}</select></label>`
}
function button(label,id,kind='line'){
  return `<button class="${kind}" id="${id}">${label}</button>`
}
function state(decision){
  return `<span class="state ${decision}"><i></i>${esc(decision)}</span>`
}
const exampleName=c=>c.project.startsWith('Sample/MP-104')?'Motor mount':c.project==='Sample/FL-220'?'Circular flange':c.project
function identify(c){
  $('part').innerHTML=esc(exampleName(c))+' '+icon('down',19)
  $('meta').innerHTML=`<span>${esc(c.project.replace(/^Sample\//,''))}</span><span>REV A → ${esc(c.revision)}</span><span>STEP · mm</span>`
  $('rev').textContent=c.revision
  document.title=c.project+' · '+c.revision+' — Redline'
}
async function track(job,token=++epoch,replay=false){
  if(token!==epoch)return
  $('toast').hidden=true
  $('rail').scrollTop=0
  dialog.close()
  row=job
  identify(job.case)
  $('export').disabled=true
  if(['queued','running'].includes(job.state)){
    clearScene('Measuring the STEP pair…')
    $('rail').innerHTML=`<h2>Analyzing revision</h2><p class="muted">Checking each solid and interpreting the original request.</p><div class="progress"></div>`
    $('action').innerHTML=button('Cancel analysis','cancel')
    $('cancel').onclick=async()=>{await api('runs/'+job.id+'/cancel',{})}
    while(['queued','running'].includes(job.state)){
      await wait(500)
      if(token!==epoch)return
      job=await api('runs/'+job.id)
      if(token!==epoch)return
    }
  }
  row=job
  if(!row.result){
    clearScene('No measurements available.')
    $('rail').innerHTML=`<h2>Analysis ${esc(row.state)}</h2><p>Retry to start a new run.</p>`
    $('action').innerHTML=button('Retry analysis','retry','dark')
    $('retry').onclick=()=>start(job.case,{mode:job.config.mode,retry:true})
    return
  }
  $('export').disabled=false
  selected=row.result.findings[0]
  showScene(row.result,pick)
  renderRail(replay)
}
async function start(c,settings={mode:source}){
  const token=++epoch
  const job=await api('cases/'+c.id+'/runs',settings)
  return track(job,token,job.state==='done' && !settings.retry)
}
async function sample(key){
  const c=await api('cases',{fixture:key})
  await start(c)
}
function samples(){
  modal('Open a sample',`<p>Generated STEP pairs. Each starts with the same original for its design.</p>${Object.entries(names).map(([key,name])=>`<button class="entry" data-sample="${key}">${icon('cube',20)}<span>${name}<small>${key==='flange'?'FL-220':'MP-104'} · Rev ${key==='C'?'C':'B'}</small></span>${icon('right')}</button>`).join('')}`)
  for(const el of dialog.querySelectorAll('[data-sample]'))el.onclick=()=>sample(el.dataset.sample)
}
$('part').onclick=samples

function featureName(f){
  const {x_mm:x,y_mm:y}=point(f)
  if(!x&&!y)return 'Center bore'
  return ((y>0?'Rear':y<0?'Front':'')+(x>0?' right':x<0?' left':'')+' hole').trim().replace(/^./,c=>c.toUpperCase())
}
function pick(f){
  selected=f
  target(f)
  highlight()
}
function highlight(){
  const text=row.case.note,quote=selected?.quote,index=quote?text.indexOf(quote):-1
  $('quote').innerHTML=index===-1?esc(text):esc(text.slice(0,index))+`<mark class="${tone(selected)}">${esc(quote)}</mark>`+esc(text.slice(index+quote.length))
  for(const node of $('findings').children)node.setAttribute('aria-pressed',String(node.id===selected?.id))
}
function finding(f){
  const p=point(f)
  const moved=f.before&&f.after&&(Math.hypot(f.before.x_mm-f.after.x_mm,f.before.y_mm-f.after.y_mm)>.001)
  const value=moved&&dia(f.before)===dia(f.after)?
    '('+number(f.before.x_mm)+', '+number(f.before.y_mm)+') <span>→</span> ('+number(f.after.x_mm)+', '+number(f.after.y_mm)+')':
    !f.before&&!f.after?'Expected '+dia(f.expected):dia(f.before)+' <span>→</span> '+dia(f.after)
  const explain=f.kind==='extra'&&f.before&&f.after&&f.before.x_mm===f.after.x_mm&&f.before.y_mm===f.after.y_mm?
  `This hole should remain at ${dia(f.before)} mm. It is ${number(Math.abs(f.after.diameter_mm-f.before.diameter_mm))} mm ${f.after.diameter_mm>f.before.diameter_mm?'wider':'narrower'} than requested.`:esc(f.explanation)
  return `<button class="finding ${tone(f)}" id="${esc(f.id)}" aria-pressed="false">
    <span class="row"><b>${esc(f.id)}</b><strong>${featureName(f)}</strong><span class="kind">${icon(f.kind==='matched'?'check':'warn',14)}${kinds[f.kind]}</span></span>
    <span class="value">${value} <small>mm</small></span>
    <span class="detail">${explain}<span class="coords">${icon('target',14)} X ${number(p.x_mm)} &nbsp; Y ${number(p.y_mm)} &nbsp;·&nbsp; ${!f.after?'Absent in revision':'Through'}</span></span>
  </button>`
}
function renderRail(replay=false){
  const {result:r,case:c,config}=row
  const {decision:d,findings}=r
  const history=c.state!=='current'||!row.latest
  const last=row.reviews.at(-1)
  const provider=r.solid_difference?'Solid comparison':config.manual?'Manual entry':r.intent?modes[r.intent.provider]||r.intent.provider:'Analysis blocked'
  const demo=c.project.startsWith('Sample/')
  $('rail').innerHTML=`
    <div class="row"><h2>Review summary</h2>${state(d)}</div>
    <p class="summary">${esc(r.reason)}</p>
    ${demo?`<button id="switch" class="row line">${icon('cube')}<b>Rev ${esc(c.revision)}</b>${c.project==='Sample/MP-104'?names[c.revision]||'Supplier file':c.project==='Sample/FL-220'?names.flange:names.unclear}<small>Sample</small>${icon('down')}</button>`:''}
    <section><div class="row"><h3>Change request</h3><button class="method" id="method" title="Interpretation settings">${icon('sliders',14)}${esc(provider)}</button></div>
    <p id="quote"></p>${config.manual?`<p>Manual entry · ${esc(config.manual)}</p>`:''}</section>
    <section><div class="row"><h3>Findings <span class="count">${findings.length}</span></h3><button class="textButton" id="evidence">Evidence ${icon('right',14)}</button></div>
    <div id="findings">${findings.map(finding).join('')}</div>
    ${r.solid_difference?solidEvidence(r.solid_difference):findings.length?'':`<p class="muted">${r.original?'No dimensional differences to highlight.':'Check the input files and retry.'}</p>`}</section>
    ${row.state==='failed'?button('Retry analysis','retry','line'):''}
    ${last?`<button id="receipt" class="entry">${icon('inbox')}<span>${esc(last.actor)} · ${esc(last.action)}<small>Purchasing simulator · ${esc(last.status)}</small></span>${icon('right')}</button>`:''}`
  $('action').innerHTML=`
    ${history||replay?`<div class="replay">${history?'Historical revision · read only':'Saved analysis · replay'}</div>`:''}
    <button class="primary ${d==='PASS'?'approve':''}" id="draft">${icon(d==='PASS'?'check':'edit',18)}${history?'View draft':row.state==='failed'?'Review interpretation':verbs[d]}${icon('arrow',19)}</button>
    <small>${history?'Open History for the latest revision.':'Human review required · No messages sent'}</small>`
  if(demo)$('switch').onclick=samples
  if($('receipt'))$('receipt').onclick=async()=>{
    const current=await api(runPath())
    const delivery=current.reviews.at(-1)
    modal('Purchasing simulator',`<p>${esc(delivery.actor)} · ${esc(delivery.action)} · ${esc(delivery.status)}</p><p>${esc(delivery.reason)}</p><pre>${esc(delivery.draft)}</pre><p>Attempts · ${delivery.attempts}</p>`+
      (delivery.status==='failed'?button('Retry delivery','redeliver','dark'):button('See history','receipts','dark')))
    if($('receipts'))$('receipts').onclick=historyList
    if($('redeliver'))$('redeliver').onclick=async()=>{
      await api('outbox/'+delivery.idempotency_key+'/retry',{})
      await track(await api(runPath()))
    }
  }
  if($('retry'))$('retry').onclick=()=>start(c,{mode:config.mode,retry:true})
  $('method').onclick=settings
  $('evidence').onclick=evidence
  $('draft').onclick=row.state==='failed'?settings:()=>draft(history)
  for(const f of findings)$(f.id).onclick=()=>pick(f)
  highlight()
}
function settings(){
  modal('Interpret request',`<form>
  <p>The reader receives only the original feature inventory and the request. Local AI requires a configured Ollama model.</p>
  ${modeOptions(row.config.mode)}
  <details><summary>Enter a manual interpretation</summary>
  <p>${esc(row.case.note)}</p>
  <label>Exact supporting words<input name="evidence" maxlength="4000"></label>
  <label>Explicit instruction<textarea name="manual" placeholder="Set H2 to 12 mm." maxlength="4000"></textarea></label>
  <small>Manual interpretations use offline rules and always require human review.</small></details>
  <button type="submit" class="dark">Run again</button></form>`)
  submit(form=>start(row.case,{...Object.fromEntries(form),mode:String(form.get("mode")),retry:true}))
}
function draft(readonly){
  const {case:c,result:r,reviews}=row
  const last=reviews.at(-1)
  const options={correct:'Request correction',clarify:'Ask for clarification',reject:'Reject recommendation',approve:'Approve revision'}
  const action=({PASS:'approve',CLARIFY:'clarify',HOLD:'correct'})[r.decision]||'reject'
  modal(readonly?'Saved draft':verbs[r.decision],`<p>${esc(c.project)} · Rev ${esc(c.revision)} · Local purchasing simulator</p><form>
  <label>Draft<textarea name="draft" rows="7" maxlength="6000" ${readonly?'readonly':''}>${esc(last?.draft??r.draft)}</textarea></label>
  ${readonly?'':`<div class="paired"><label>Reviewer<input name="actor" required maxlength="80" placeholder="Your name"></label>
  <label>Decision<select name="action">${Object.keys(options).filter(k=>k!=='approve'||r.decision==='PASS').map(k=>`<option value="${k}" ${k===action?'selected':''}>${options[k]}</option>`).join('')}</select></label></div>
  <label>Reason<input name="reason" required maxlength="2000" placeholder="What did you verify?"></label>
  <button type="submit" class="dark">Record decision ${icon('arrow')}</button>
  <small>This stores a local receipt. Nothing leaves Redline.</small>`}
  </form>`)
  submit(async form=>{
    const saved=await api(runPath()+'/reviews',{...Object.fromEntries(form),revision:c.revision,previous:last?.id??null})
    row=saved
    dialog.close()
    renderRail()
    notify('Decision recorded in review history')
  })
}
function exports(){
  modal('Export evidence',`<p>${esc(row.case.project)} · Revision ${esc(row.case.revision)} · ${esc(row.result.decision)}</p>`+
  ['pdf','json'].map(type=>`<a class="entry" href="/api/${runPath()}/report.${type}" download>${icon('file',20)}<span>${type==='pdf'?'Print-ready PDF':'Full analysis JSON'}<small>${type==='pdf'?'Findings, request and review':'Geometry, file hashes and audit history'}</small></span>${icon('export')}</a>`).join(''))
}
$('export').onclick=exports
function solidEvidence(solid){
  return `<table><thead><tr><th>Solid volume</th><th>mm³</th></tr></thead><tbody>
    ${[['original_mm3','Original'],['revised_mm3','Revised'],['removed_mm3','Removed'],['added_mm3','Added']]
      .map(([key,label])=>`<tr><td>${label}</td><td>${number(solid[key])}</td></tr>`).join('')}</tbody></table>
    <p class="muted">Open CASCADE compared material in the supplied coordinate frame. Review feature correspondence separately.</p>`
}
function evidence(){
  const r=row.result
  const format=h=>h?`${dia(h)} · (${number(h.x_mm)}, ${number(h.y_mm)})`:'Absent'
  modal('Measurement evidence',`<p>${esc(row.case.project)} · Rev ${esc(row.case.revision)} · Dimensions in mm</p>
  ${r.original?`<small>Original and revised coordinates use the same center and axes. Numerical threshold 0.001 mm.</small>
  <table><thead><tr><th>ID</th><th>Original</th><th>Revised</th></tr></thead><tbody>${r.matches.map(m=>`<tr><td>${esc(m.id)}</td><td>${format(m.before)}</td><td>${format(m.after)}</td></tr>`).join('')}</tbody></table>
  <p>${number(r.original.width_mm)} × ${number(r.original.length_mm)} × ${number(r.original.thickness_mm)} mm<br>Volume change ${number(r.revised.volume_mm3-r.original.volume_mm3)} mm³</p>
  <small>${esc(r.original.validation)} · Residual volumes ${r.original.residual_mm3.toPrecision(3)} and ${r.revised.residual_mm3.toPrecision(3)} mm³</small>`:r.solid_difference?solidEvidence(r.solid_difference):esc(r.reason)}
  <h3>File hashes · SHA-256</h3><small>Original</small><code>${esc(row.case.original)}</code><small>Revised</small><code>${esc(row.case.revised)}</code>
  <h3>Audit trail</h3>${row.audit.map(a=>`<p>${esc(a.event)} <small>${date(a.created_utc)}</small></p>`).join('')}
  ${button('Export report','download','dark')}`)
  $('download').onclick=exports
}
async function historyList(){
  const {cases,watch}=await api('cases')
  const receipts=await api('inbox')
  modal('Review history',`<p>Open a saved run to replay its measurements.</p>`+
    cases.map(c=>`<button class="entry" data-case="${c.id}">${icon('history',19)}<span>${esc(c.project)} · ${esc(c.revision)}<small>${date(c.created_utc)} · ${esc(c.action||c.state)}</small></span>${state(c.decision||c.run_state||'New')}${icon('right')}</button>`).join('')+
    `<h3>Purchasing simulator</h3>${receipts.map(r=>`<details><summary>${esc(r.payload.project)} · ${esc(r.payload.revision)} · ${esc(r.payload.action)}</summary><p>${esc(r.payload.reason)}</p><pre>${esc(r.payload.draft)}</pre><small>${esc(r.receipt)}</small></details>`).join('')||'<p>No receipts yet.</p>'}`+
    Object.entries(watch).map(([k,v])=>`<p>Watch folder · ${esc(k)} · ${esc(v)}</p>`).join(''))
  for(const el of dialog.querySelectorAll('[data-case]'))el.onclick=async()=>{
    const c=cases.find(c=>c.id===el.dataset.case)
    const jobs=await api('cases/'+c.id+'/runs')
    if(!jobs.length)return start(c)
    modal(c.project+' · '+c.revision,jobs.map(j=>`<button class="entry" data-job="${j.id}"><span>${esc(modes[j.mode])}<small>${date(j.created_utc)}</small></span>${state(j.decision||j.state)}${icon('right')}</button>`).join(''))
    for(const b of dialog.querySelectorAll('[data-job]'))b.onclick=async()=>track(await api('runs/'+b.dataset.job),++epoch,true)
  }
}
$('history').onclick=historyList
$('help').onclick=()=>modal('Viewer controls','<p>Drag or use the arrow keys to orbit. Pinch, scroll or press + and − to zoom. Press Home to reset.</p><p>Select a label or finding to frame a hole. Section cuts through its center. Drag the A/B slider to wipe between revisions.</p>')
function newReview(){
  modal('New review',`<form>
  <div class="paired"><label>Part or project<input name="project" maxlength="64" required placeholder="Part ID"></label><label>Revision<input name="revision" required maxlength="20" value="B"></label></div>
  <div class="paired">${['original','revised'].map(k=>`<label class="drop">${icon('upload',19)}${k==='original'?'Original':'Revised'} STEP<input type="file" required accept=".step,.stp" name="${k}"><small>Choose or drop file</small></label>`).join('')}</div>
  <small>8 MiB per file · Centered plates or flanges · Through holes · mm</small>
  <label>Change request<textarea name="note" rows="3" maxlength="4000" required placeholder="Describe the intended changes"></textarea></label>
  ${modeOptions(source)}
  <button type="submit" class="dark">Compare revisions ${icon('arrow')}</button>
  </form>${button('Open a sample','sample','textButton')}`)
  $('sample').onclick=samples
  for(const input of dialog.querySelectorAll('[type=file]'))input.onchange=()=>input.nextElementSibling.textContent=input.files[0]?.name||'Choose or drop file'
  submit(async form=>{
    const mode=form.get('mode')
    form.delete('mode')
    const c=await api('cases',form)
    await start(c,{mode})
  })
}
$('new').onclick=newReview
async function init(){
  clearScene('Opening workspace…')
  const index=await api('cases')
  source=index.mode
  const current=index.cases[0]
  if(!current)return sample('B')
  if(!current.run_id)return start(current)
  await track(await api('runs/'+current.run_id),++epoch,true)
}
init().catch(err=>{clearScene('Could not load the workspace. Use New review to retry.');errorHandler(err)})
