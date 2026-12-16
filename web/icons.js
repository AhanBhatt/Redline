const paths={
  history:'M3 4v6h6 M3 10a9 9 0 1 1 1 7 M12 7v5l3 2',
  export:'M12 3v12m-4-4 4 4 4-4M4 15v5h16v-5',
  plus:'M4 12h16M12 4v16',minus:'M4 12h16',
  layers:'m2 8 10-5 10 5-10 5z M2 12l10 5 10-5M2 16l10 5 10-5',
  down:'m6 9 6 6 6-6',right:'m9 6 6 6-6 6',arrow:'M3 12h17m-6-6 6 6-6 6',
  cube:'m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10',
  top:'M3 5h18v14H3z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  fit:'M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6 M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
  section:'M4 4h16v16H4z M3 21 21 3M10 20l10-10m-4 10 4-4',
  mouse:'M5 8a7 7 0 0 1 14 0v7a7 7 0 1 1-14 0z M12 6v4',
  check:'m4 12 5 5L20 6',x:'M5 5l14 14M5 19 19 5',
  file:'M6 2h8l5 5v15H5V2z M14 2v6h5M9 12h6m-6 4h4',
  edit:'m16 3 5 5L8 21H3v-5z M13 6l5 5',
  target:'M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0 M12 1v5m0 12v5M1 12h5m12 0h5',
  upload:'M12 16V3M7 8l5-5 5 5M4 15v5h16v-5',
  inbox:'M2 14l4-10h12l4 10v6H2z M2 14h6l1 3h6l1-3h6',
  warn:'M12 3 2 21h20z M12 10v4m0 3v.25',
  sliders:'M4 8h6m4 0h6M4 16h10m4 0h2 M10 5v6m6 2v6',
}
export const icon=(name,size=17)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`
export const $=id=>/** @type {any} */(document.getElementById(id))
export const esc=value=>String(value??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';')
export const number=n=>String(+n.toFixed(4))
export const dia=h=>h?'Ø'+number(h.diameter_mm):'—'
export const tone=f=>f.kind==='matched'?'good':f.kind==='unclear'?'query':'bad'
export const point=f=>f.after??f.before??f.expected
