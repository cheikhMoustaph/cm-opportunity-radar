const $ = id => document.getElementById(id)
const esc = v => String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const paths = {
 radar:'M22 12a10 10 0 1 1-10-10 M18 12a6 6 0 1 1-6-6 M12 12 21 3 M13 12a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
 grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 save:'M6 3h12v18l-6-4-6 4z', calendar:'M3 5h18v16H3z M3 10h18 M8 3v4 M16 3v4 M8 15h3',
 source:'M3 6a9 3 0 1 0 18 0 9 3 0 1 0-18 0v12a9 3 0 0 0 18 0V6 M3 12a9 3 0 0 0 18 0',
 settings:'M3 6h5m4 0h9M3 18h10m4 0h4M8 4h4v4H8zM13 16h4v4h-4z',
 scan:'M3 9a9 9 0 0 1 16-3l2 3m0-6v6h-6 M21 15a9 9 0 0 1-16 3l-2-3m0 6v-6h6',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0 M15 15l6 6',
 verified:'M12 2l8 3v6q0 7-8 11-8-4-8-11V5z M8.5 12l2.5 2.5 5-5',
 spark:'M10 3q1 9 9 10-8 1-9 9-1-8-9-9 8-1 9-10 M19 2v6 M16 5h6',
 gpu:'M5 5h14v14H5z M9 9h6v6H9z M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3',
 code:'M7 6l-6 6 6 6m10-12 6 6-6 6m-3-15-4 18',
 trophy:'M7 3h10v6a5 5 0 0 1-10 0z M7 5H3q0 7 5 7 M17 5h4q0 7-5 7 M12 14v6m-5 1h10',
 branch:'M6 3v12m0 0a3 3 0 1 1 0 6 3 3 0 1 1 0-6 M18 3a3 3 0 1 1 0 6 3 3 0 1 1 0-6 M18 9q0 6-10 7',
 bag:'M3 7h18v14H3z M9 7V3h6v4 M3 12q9 4 18 0 M12 13v3',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l4 2',
 close:'M5 5l14 14M5 19 19 5',left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',out:'M6 18 18 6M6 6h12v12'
}
const icon = k => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`
const cats = {
 'AI credits':['spark','#7445c2','#f1ebff'],'Dev resources':['code','#2461bf','#e8f2ff'],
 'Hackathons':['trophy','#ad5d0b','#fff1db'],'GPU offers':['gpu','#007e87','#dcf7f7'],
 'Open source':['branch','#337251','#e5f6ee'],'Business':['bag','#bd476a','#ffebf1']
}
const pages = {Overview:'grid',Saved:'save',Deadlines:'calendar',Sources:'source',Providers:'settings'}
let data, page='Overview', category='', query='', status='', sort='Highest score', offset=0, timer
const limit=10
const date = d => d ? new Date(d+'T00:00Z').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'}) : 'No date listed'
const when = d => d ? new Date(d).toLocaleString('en-US',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}) : 'Never'
const badge = r => r.verified ? `<span class="tag good">${icon('verified')}Source verified</span>` : `<span class="tag warn">${icon('clock')}Unverified</span>`
const bookmark = r => `<button class="book ${r.saved?'on':''}" aria-label="${r.saved?'Unsave':'Save'} ${esc(r.title)}" data-save="${r.id}">${icon('save')}</button>`
const options = (list,val) => list.map(x=>`<option ${x===val?'selected':''}>${x}</option>`).join('')
const usd = value => '$'+value.toLocaleString('en-US',{maximumFractionDigits:2})
function theme(mode){
 document.documentElement.dataset.theme=mode
 $('theme').textContent=mode==='dark'?'Light':'Dark'
 $('theme').setAttribute('aria-pressed',mode==='dark')
}
theme(localStorage.getItem('theme') || (matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light'))
$('theme').onclick=()=>{
 const next=document.documentElement.dataset.theme==='dark'?'light':'dark'
 localStorage.setItem('theme',next)
 theme(next)
}
$('logo').innerHTML=icon('radar')
function navButton(name,k,n=''){
 return `<button data-page="${name}" class="${cats[name]?'cat ':''}${(category||page)===name?'active':''}">${icon(k)}${name}<b>${n}</b></button>`
}
function summary(){
 const rows=data.items, saved=rows.filter(r=>r.saved).length, dated=rows.filter(r=>r.due).length
 $('nav').innerHTML='<span class="caption">Workspace</span>'+Object.entries(pages).map(([p,k])=>navButton(p,k,p==='Saved'?saved:p==='Deadlines'?dated:'')).join('')+'<hr><span class="caption">Categories</span>'+Object.entries(cats).map(([p,[k]])=>navButton(p,k,rows.filter(r=>r.category===p).length)).join('')
 $('bottom').innerHTML=navButton('Settings','settings')+'<small><i class="dot"></i>Local database</small>'
 $('title').textContent=category || (page==='Overview'?'Opportunity radar':page)
 const last=data.sources.slice(1).map(s=>s.updated).filter(Boolean).sort().pop()
 const errors=data.sources.filter(s=>s.error).length
 $('stamp').textContent=(data.busy?'Scanning public sources…':last?'Last scan '+when(last):'Ready for first scan')+(errors?' · '+errors+' source errors':'')
 $('sync').disabled=data.busy
 $('sync').innerHTML=icon('scan')+(data.busy?'Scanning…':'Scan now')
 $('hero').innerHTML=page==='Overview'?[['radar','Opportunities',rows.length],['verified','Source verified',rows.filter(r=>r.verified).length],['calendar','Due in 30 days',rows.filter(r=>!r.expired&&r.due&&r.days>=0&&r.days<=30).length],['spark','Largest listed value',rows.filter(r=>r.verified&&!r.expired&&r.usd).length?usd(Math.max(...rows.filter(r=>r.verified&&!r.expired).map(r=>r.usd||0))):'—']].map(([k,label,n])=>`<div class="metric"><span>${icon(k)}${label}</span><b>${n}</b></div>`).join(''):''
}
function render(){
 summary()
 if(page==='Providers'){
  const u=data.exa
  $('view').innerHTML=`<div class="panel"><div class="flex"><h2>Exa Search</h2><span class="tag ${u.enabled&&!u.paused&&!u.capped?'good':'warn'}">${!u.enabled?'Disabled':u.paused?'Paused':u.capped?'Limit reached':'Enabled'}</span></div>
  <p>Free sources run independently. Exa results enter as unverified leads. Only a server operator can configure credentials and spending limits.</p>
  <div class="usage"><div>Requests today<strong>${u.today} / ${u.daily}</strong></div><div>Reserved this month<strong>${usd(u.reserved)} / ${usd(u.budget)}</strong></div><div>Reported cost (USD)<strong>${u.reported.toFixed(6)}</strong></div><div>Cached searches<strong>${u.cached} / 6</strong></div></div>
  <p>UTC accounting · ${u.failures} incomplete or failed attempts this month. Reported cost excludes missing prices. Reservations include retries and errors. Verify billing at the provider.</p>
  <button id="pause" ${u.enabled?'':'disabled'}>${u.paused?'Resume':'Pause'} Exa</button></div>
  <div class="panel"><h2>Free collection</h2><p>${data.sources.filter(s=>s.name!=='Exa'&&s.updated&&!s.error).length} successful directory, feed and API checks on latest attempts. Review individual queries in Sources.</p></div>`
  $('pause').onclick=async()=>{await api('exa/'+(u.paused?'resume':'pause'),{});await refresh()}
  return
 }
 if(page==='Sources'){
  $('view').innerHTML='<div class="panel"><h2>Collection history</h2><p>Latest attempt per source. Counts include overlapping matches. A failed scan keeps earlier records.</p></div>'+data.sources.map(s=>`<div class="panel"><div class="flex"><strong>${esc(s.name)}</strong><span class="tag ${s.error?'warn':'good'}">${esc(s.error|| (s.updated?s.total+' matches':'Pending'))}</span></div><small>${when(s.updated)}</small>${s.url?`<a target="_blank" rel="noreferrer" href="${esc(s.url)}">Open feed ${icon('out')}</a>`:s.name==='Exa'?'<p>Optional search provider</p>':'<p>Local snapshot · reviewed Dec 26, 2026</p>'}</div>`).join('')
  return
 }
 if(page==='Settings'){
  $('view').innerHTML=`<div class="panel"><h2>Local storage</h2><p>${data.items.length} records in SQLite. Changes are saved on this device.</p></div><div class="panel"><h2>Automatic scans</h2><p>${data.interval>0?'Every '+data.interval+' minutes':'Disabled'}. Set RADAR_INTERVAL_MINUTES and restart to change this interval. Zero enables manual scans only.</p></div><div class="panel"><h2>Telegram · ${esc(data.telegram)}</h2><p>Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in the server environment to enable alerts. Source-verified items scoring 80+ and saved deadlines within 7 days qualify.</p></div><div class="panel"><h2>Verification</h2><p>Source verified means a reviewed listing or GitHub repository was confirmed within 30 days. Availability, eligibility and extracted dates still need review. RSS articles, Exa and community leads remain unverified. Listed values are advertised amounts or ceilings, never expected payouts. Dates are compared against UTC calendar days.</p></div>`
  return
 }
 $('view').innerHTML=`<div class="tools"><label class="search">${icon('search')}<input type="search" aria-label="Search" id="q" placeholder="Search opportunities…" value="${esc(query)}"></label>
 <select aria-label="Category" id="category">${options(['All categories',...Object.keys(cats)],category)}</select>
 <select aria-label="Verification" id="status">${options(['All statuses','Source verified','Unverified','Due in 30 days','Registered','Eligible','Ineligible','Applied','Expired'],status)}</select>
 <select aria-label="Sort" id="sort">${options(['Highest score','Deadline first','Newest first'],sort)}</select></div><div id="results"></div>`
 $('q').oninput=e=>{query=e.target.value;offset=0;table()}
 $('category').onchange=e=>{category=e.target.selectedIndex?e.target.value:'';offset=0;render()}
 $('status').onchange=e=>{status=e.target.selectedIndex?e.target.value:'';offset=0;table()}
 $('sort').onchange=e=>{sort=e.target.value;offset=0;table()}
 table()
}
function table(){
 const rows=data.items.filter(r=>(page!=='Saved'||r.saved)&&(page!=='Deadlines'||r.due)&&(!category||category===r.category)&&
 (!status||status===r.fit||status===r.registration||(status==='Due in 30 days'&&!r.expired&&r.due&&r.days>=0&&r.days<=30)||status===(r.verified?'Source verified':'Unverified')||(status==='Expired'&&r.expired))&&
 [r.title,r.provider,r.category,r.body,r.audience,r.region,r.registration].join(' ').toLowerCase().includes(query.trim().toLowerCase()))
 if(sort==='Deadline first')rows.sort((a,b)=>((a.days<0?1e7:a.days??1e8)-(b.days<0?1e7:b.days??1e8)))
 if(sort==='Newest first')rows.sort((a,b)=>b.created.localeCompare(a.created))
 if(offset>=rows.length)offset=0
 $('results').innerHTML=rows.length?`<table><thead><tr>${['Opportunity','Category','Verification','Deadline','Score',''].map(t=>'<th>'+t+'</th>').join('')}</tr></thead><tbody>${rows.slice(offset,offset+limit).map(r=>{
 const [k,c,bg]=cats[r.category]
 return `<tr data-id="${r.id}" style="--c:${c};--bg:${bg}"><td><button class="name"><span class="tile">${icon(k)}</span><span>${esc(r.title)}<small>${esc(r.provider)}${r.usd?' · '+usd(r.usd)+' listed':''}${r.registration==='Not started'?'':' · '+esc(r.registration)}${r.fit==='Unchecked'?'':' · '+r.fit}</small></span></button></td>
 <td><span class="tag">${r.category}</span></td><td>${badge(r)}</td><td>${r.expired?'Expired':r.due?date(r.due):'<small>—</small>'}${r.personal&&r.personal===r.due?' *':''}</td>
 <td><div class="score">${r.score}<div class="bar"><i style="width:${r.score}%"></i></div></div></td><td>${bookmark(r)}</td></tr>`
 }).join('')}</tbody></table><footer>${offset+1}–${Math.min(offset+limit,rows.length)} of ${rows.length} opportunities <div class="flex"><button aria-label="Previous" data-step="-1" ${offset?'':'disabled'}>${icon('left')}</button><button aria-label="Next" data-step="1" ${offset+limit>=rows.length?'disabled':''}>${icon('right')}</button></div></footer>`:'<div class="empty">'+(page==='Saved'&&!data.items.some(r=>r.saved)?'Use the bookmark icon to save opportunities.':'No matches. Try a different search or filter.')+'</div>'
}
function details(id){
 const r=data.items.find(r=>r.id===id), d=$('drawer')
 d.innerHTML=`<div class="flex">${badge(r)}${bookmark(r)}<button class="close" aria-label="Close">${icon('close')}</button></div>
 <h2>${esc(r.title)}</h2><p>${esc(r.body||'Read the original listing for details.')}</p>
 <a class="primary" target="_blank" rel="noreferrer" href="${esc(r.url)}">Open listing ${icon('out')}</a>
 <span class="caption">Source evidence</span>
 ${r.sources.map(s=>`<strong>${esc(s.source)} · ${date(s.checked)}</strong><p>${esc(s.proof||'Unverified lead. No independent confirmation.')}</p>${s.origin?`<a href="${esc(s.origin)}" target="_blank" rel="noreferrer">Original post</a>`:''}`).join('')}
 <p>Confirm terms and availability with the provider.</p>
 <label class="caption" for="fit">Eligibility</label><p>${esc(r.audience)}</p>
 <p>Geographic mentions · ${esc(r.region)} (check restrictions)</p><p>Estimated value · ${r.usd?usd(r.usd)+" advertised, subject to terms":"Unknown"}</p><select id="fit">${options(['Unchecked','Eligible','Ineligible'],r.fit)}</select>
 <label class="caption" for="registration">Registration</label>
 <select id="registration">${options(['Not started','Applied','Registered','Accepted','Rejected'],r.registration)}</select>
 <label class="caption" for="personal">Personal deadline</label><p>Source date · ${date(r.published_due)}</p>
 <input type="date" id="personal" value="${esc(r.personal)}"><small>An upcoming reminder can bring the date forward. An asterisk marks a personal reminder.</small>
 <span class="caption">Priority score · ${r.score}/100</span>
 <p>${r.score?Object.entries(r.points).map(([k,v])=>k+(v<0?' ':' +')+v).join('<br>'):'Expired or ineligible'}</p>`
 d.querySelector('.close').onclick=()=>d.close()
 for(const field of ['fit','personal','registration'])$(field).onchange=e=>edit(id,field,e.target.value)
 if(!d.open){d.showModal();d.scrollTop=0}
}
async function api(path,body){
 const response=await fetch('/api/'+path,body?{method:'POST',headers:{'X-Radar':'1'},body:JSON.stringify(body)}:{})
 if(!response.ok)throw Error('Request failed')
 return response.json()
}
async function refresh(){
 clearTimeout(timer)
 data=await api('state')
 if($('q') && document.activeElement===$('q')){summary();table()}else render()
 timer=setTimeout(refresh,data.busy?1500:60000)
}
async function edit(id,field,value){
 await api('edit',{id,field,value})
 await refresh()
 if($('drawer').open){details(id);$(field)?.focus()}
}
document.addEventListener('click',e=>{
 const el=e.target.closest('button[data-page],button[data-save],button[data-step],tr[data-id]')
 if(!el)return
 const x=el.dataset
 if(x.page){
  page=cats[x.page]?'Overview':x.page; category=cats[x.page]?x.page:'';query=status='';offset=0
  sort=page==='Deadlines'?'Deadline first':'Highest score';render()
 }else if(x.save)edit(+x.save,'saved',!data.items.find(r=>r.id===+x.save).saved)
 else if(x.step){offset+=limit*Number(x.step);table();$('view').scrollIntoView()}
 else details(+x.id)
})
$('sync').onclick=async()=>{$('sync').disabled=true;await api('sync',{});await refresh()}
window.onunhandledrejection=()=>{$('sync').disabled=false;$('toast').textContent='Request failed. Check the local server and retry.';$('toast').hidden=false;setTimeout(()=>$('toast').hidden=true,4500)}
refresh()
