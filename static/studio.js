'use strict'
const $=q=>document.querySelector(q), all=q=>Array.from(document.querySelectorAll(q))
const esc=x=>String(x).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';')
const glyphs={
 Dashboard:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 Projects:'M2 6q0-2 2-2h6l3 3h7q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z',
 Editor:'M3 5h18v14H3z M8 5v14 M16 5v14 M11 10l3 2-3 2z',
 Exports:'M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5',
 link:'M10 14a5 5 0 0 0 7 0l4-4a5 5 0 0 0-7-7l-2 2M14 10a5 5 0 0 0-7 0l-4 4a5 5 0 0 0 7 7l2-2',
 upload:'M12 16V3M6 9l6-6 6 6M3 15v5h18v-5',
 star:'M10 4q0 8 8 8-8 0-8 8 0-8-8-8 8 0 8-8zM19 1v6m-3-3h6',
 heart:'M12 21 3 12C-3 4 7 0 12 7c5-7 15-3 9 5z',
 comment:'M21 11a9 9 0 0 1-12 8l-6 2 1-6a9 9 0 1 1 17-4z',
 share:'M3 19q1-12 11-12V3l8 8-8 7v-4q-7-1-11 5z',
 play:'M6 4l14 8-14 8z',pause:'M7 4v16M17 4v16',save:'M4 3h13l4 4v14H3V3zM8 3v6h8V3M8 20v-7h8v7'
}
const icon=n=>'<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="'+glyphs[n]+'"/></svg>'
const colors={'FFAC42':'Sky blue','59FCBC':'Lime','54EFFF':'Gold','FFBD99':'Lavender',FFFFFF:'White'}
const hex=c=>'#'+c.match(/../g).reverse().join('')
const templates={pop:'Highlight',punch:'Punch',quiet:'Minimal'}
let library=[],project,clip,draft,dirty=false,current='Dashboard',timer,sourceURL,monitor=0
const defaults={style:'pop',color:'FFAC42'}

const empty=t=>'<div class="empty">'+t+'</div>'
const date=t=>new Date(t*1000).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})
const time=t=>Math.floor(t/60)+':'+(t%60).toFixed(2).padStart(5,'0')
const say=t=>{clearTimeout(timer);$('#toast').textContent=t;$('#toast').hidden=false;timer=setTimeout(()=>$('#toast').hidden=true,4800)}
async function api(path,body,method=body?'POST':'GET',signal){
 const opt={method,signal}
 if(method!=='GET'){opt.headers={'X-Cutroom':'local'};if(body)opt.body=body}
 if(body&&!(body instanceof FormData)){opt.headers['Content-Type']='application/json';opt.body=JSON.stringify(body)}
 const r=await fetch(path,opt)
 if(!r.ok){const d=await r.json().catch(()=>({}));throw Error(d.error||(r.status===413?'Choose a video below 4 GB.':'Request failed ('+r.status+'). Check Terminal.'))}
 return r.json()
}
window.onunhandledrejection=e=>say(e.reason.message)
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=true}}
function phone(wall=false){
 return '<div class="phone">'+(wall?'<img class="wall" src="/static/ridge.svg" alt=""><video hidden class="blur" muted playsinline loop></video>':'')+'<video class="source" playsinline '+(wall?'muted loop hidden':'preload="auto"')+'></video><div class="hud">Shorts</div><div class="rail">'+icon('heart')+icon('comment')+icon('share')+'</div><div class="caption"></div><div class="by">@cutroom</div></div>'
}
function styles(box,d,update){
 box.innerHTML='<div><div class="label">Caption template</div><div class="templates">'+Object.entries(templates).map(([k,v])=>'<button type="button" data-style="'+k+'"><span class="'+k+'">'+(k==='quiet'?'Aa':'AA')+'</span><small>'+v+'</small></button>').join('')+'</div></div><div class="between"><span class="label">Accent</span><div class="swatches">'+Object.entries(colors).map(([k,v])=>'<button type="button" data-color="'+k+'" style="background:'+hex(k)+'" aria-label="'+v+'" title="'+v+'"></button>').join('')+'</div></div>'
 function sync(){box.querySelectorAll('button').forEach(b=>{const on=b.dataset.style===d.style||b.dataset.color===d.color;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)})}
 box.onclick=e=>{let b=e.target.closest('button');if(!b)return;Object.assign(d,b.dataset);sync();update()}
 sync()
}
function caption(el,d,list,i){
 const html=list.map((w,j)=>j===i?'<span style="color:'+hex(d.color)+'">'+esc(w)+'</span>':esc(w)).join(' ')
 const key=d.style+html
 if(el.dataset.key===key)return
 el.dataset.key=key;el.className='caption '+d.style;el.innerHTML=html
 el.getAnimations().forEach(a=>{a.cancel();a.play()})
}
$('nav').innerHTML=['Dashboard','Projects','Editor','Exports'].map(n=>'<button data-nav="'+n+'">'+icon(n)+n+'</button>').join('')
$('nav').onclick=e=>{let b=e.target.closest('button');if(b)go(b.dataset.nav)}
$('#mock').innerHTML=phone(true)
$('#linktab').prepend(document.createRange().createContextualFragment(icon('link')))
$('#filetab').prepend(document.createRange().createContextualFragment(icon('upload')))
$('#generate').innerHTML=icon('star')+'Generate clips'
const file=$('#file'),url=$('#url'),local=$('#mock .source'),blurVideo=$('.blur')
function demo(){
 const d=defaults
 caption($('#mock .caption'),d,d.style==='punch'?['Higher']:['Aim','higher'],d.style==='punch'?0:1)
 let w=Number($('#resolution').value)
 $('#size').textContent=w+' × '+w*16/9+'  ·  MP4  ·  Style preview'
 local.style.objectFit=$('#mode').value==='fit'?'contain':'cover'
 const show=!file.disabled&&!!sourceURL
 local.hidden=!show;blurVideo.hidden=!show||$('#mode').value!=='fit'
 for(const v of [local,blurVideo])if(!v.hidden&&current==='Dashboard')v.play().catch(()=>{});else v.pause()
}
function source(useFile){
 file.disabled=file.parentElement.hidden=!useFile;file.required=useFile
 url.disabled=url.parentElement.hidden=useFile;url.required=!useFile
 $('#linktab').classList.toggle('on',!useFile);$('#filetab').classList.toggle('on',useFile);demo()
}
$('#filetab').onclick=()=>source(true);$('#linktab').onclick=()=>source(false)
file.onchange=()=>{if(sourceURL)URL.revokeObjectURL(sourceURL);sourceURL=file.files[0]?URL.createObjectURL(file.files[0]):null;if(sourceURL)local.src=blurVideo.src=sourceURL;demo()}
$('#mode').onchange=$('#resolution').onchange=demo
styles($('#form .styles'),defaults,demo)
function rows(items){
 return items.map(d=>'<div class="row"><span class="tile">'+icon('Editor')+'</span><div><b>'+esc(d.title)+'</b><small>'+date(d.created)+' · '+d.width+'p · '+d.count+' clips · '+esc(d.error?'Attention needed':d.stage)+'</small></div><button data-open="'+d.id+'">'+(d.done?'Open':'View progress')+' →</button><button class="delete-project" data-delete="'+d.id+'" '+(d.done?'':'disabled title="Wait for processing to finish"')+'>Delete</button></div>').join('')||empty('No projects here yet.')
}
function populate(){
 $('#recent').innerHTML=rows(library.slice(0,3))
 $('#library').innerHTML=rows(library.filter(d=>d.title.toLowerCase().includes($('#search').value.toLowerCase())))
 $('#downloads').innerHTML=library.flatMap(d=>d.exports.map(x=>({...x,d}))).sort((a,b)=>b.created-a.created).map(x=>'<div class="row"><span class="tile">'+icon('Exports')+'</span><div><b>'+esc(x.d.title)+' · Clip '+x.n+'</b><small>'+date(x.created)+' · '+x.duration.toFixed(1)+'s · '+templates[x.style]+' · '+x.d.width+'p</small></div><a href="'+x.url+'" target="_blank" rel="noopener">Watch</a><a class="primary" download="Cutroom-'+x.d.id.slice(0,6)+'-'+x.n+'-'+Math.floor(x.created)+'.mp4" href="'+x.url+'">'+icon('Exports')+' MP4</a></div>').join('')||empty('Finished videos will appear here.')
}
async function refresh(){library=await api('/projects');populate()}
$('#search').oninput=populate
function leave(){
 if(dirty&&!confirm('Discard unsaved edits?'))return false
 dirty=false;$('#screen video')?.pause();return true
}
function show(n){
 current=n;$('#crumb').textContent=n
 all('section').forEach(s=>s.hidden=s.id!==n.toLowerCase())
 all('nav button').forEach(b=>b.classList.toggle('on',b.dataset.nav===n))
 demo();scrollTo(0,0)
}
async function go(n){
 if(n===current)return
 if(n==='Editor'){
  const id=project?.id||library.find(x=>x.count)?.id
  if(id)return openProject(id,clip?.n||1)
  $('#studio').innerHTML=empty('Generate a clip on the dashboard to open the editor.')
 }
 if(!leave())return
 show(n);await refresh()
}
$('#new').onclick=()=>{if(!leave())return;$('#form').reset();if(sourceURL)URL.revokeObjectURL(sourceURL);sourceURL=null;show('Dashboard');url.value='';source(false);url.focus()}
const deletingProjects=new Set()
async function deleteProject(id){
 const item=library.find(entry=>entry.id===id)
 if(!item||!item.done||deletingProjects.has(id))return
 const warning='Permanently delete "'+item.title+'" and all its source footage, clips, captions and exports? This cannot be undone.'
 if(!confirm(warning))return
 if(project?.id===id&&dirty&&!confirm('Discard unsaved edits and delete this project?'))return
 deletingProjects.add(id)
 all('[data-delete]').filter(button=>button.dataset.delete===id).forEach(button=>button.disabled=true)
 try{
  const result=await api('/projects/'+encodeURIComponent(id),null,'DELETE')
  if(project?.id===id){
   $('#screen video')?.pause()
   project=clip=draft=null;dirty=false
   $('#studio').innerHTML=empty('Select another project to edit.')
   if(current==='Editor')show('Projects')
  }
  library=library.filter(entry=>entry.id!==id);populate()
  await refresh()
  say(result.cleanup_pending?'Project deleted. Some disk cleanup will retry on restart.':'Project deleted.')
 }catch(error){say(error.message)}
 finally{
  deletingProjects.delete(id)
  all('[data-delete]').filter(button=>button.dataset.delete===id).forEach(button=>button.disabled=false)
 }
}
document.onclick=e=>{
 const remove=e.target.closest('[data-delete]')
 if(remove){deleteProject(remove.dataset.delete);return}
 const open=e.target.closest('[data-open]')
 if(open&&!deletingProjects.has(open.dataset.open))openProject(open.dataset.open)
}
async function openProject(id,n=1){
 if(deletingProjects.has(id)||!leave())return
 const d=await api('/jobs/'+id)
 project=d;show('Editor')
 if(!d.done){$('#studio').innerHTML=empty(esc(d.stage));watch(id,n);return}
 if(!d.clips.length){$('#studio').innerHTML=empty(esc(d.error||'No clips available.'));return}
 clip=d.clips[n-1]||d.clips[0];draft=structuredClone(clip.edit)
 editor()
 if(d.error)say(d.error)
}
async function watch(id,n=1){
 const token=++monitor
 while(token===monitor){
  const d=await api('/jobs/'+id)
  if(token!==monitor)return
  $('#busy').textContent=d.done?'':d.stage
  if(current==='Editor'&&project?.id===id&&!d.done)$('#studio').innerHTML=empty(esc(d.stage))
  if(d.done){
   $('#generate').disabled=false
   await refresh()
   if(d.error){say(d.error);$('#note').textContent=d.error;if(d.error.includes('403'))source(true)}
   if((current==='Dashboard'&&!d.error&&!dirty)||(current==='Editor'&&project?.id===id&&!dirty))await openProject(id,n)
   else if(!d.error)say('Export ready in Exports')
   return
  }
  await new Promise(r=>setTimeout(r,1100))
 }
}
$('#form').onsubmit=async e=>{
 e.preventDefault()
 const data=new FormData(e.target)
 for(const k in defaults)data.set(k,defaults[k])
 $('#generate').disabled=true;$('#busy').textContent='Preparing video…'
 try{let d=await api('/jobs',data);await refresh();await watch(d.id)}
 catch(err){$('#generate').disabled=false;$('#busy').textContent='';say(err.message)}
}
function editor(){
 const d=project,c=clip,max=c.duration
 const pick=d.clips.map(k=>'<button class="pick '+(k.n===c.n?'on':'')+'" data-n="'+k.n+'"><span class="between">Clip '+k.n+'<span class="score">'+k.score+'/100</span></span><small class="excerpt">'+esc(k.edit.words.map(x=>x[2]).join(' '))+'</small><small>'+time(k.start)+' · '+k.duration.toFixed(1)+'s</small></button>').join('')
 $('#studio').innerHTML='<div class="heading"><div><h1>'+esc(d.title)+'</h1><small>'+esc(d.quality)+' · Clip '+c.n+'</small></div><div class="line actions"><small id="saved">Saved</small><button id="save">'+icon('save')+'Save</button><button class="primary" id="export">'+icon('Exports')+'Export MP4</button></div></div>'+
 '<div class="work"><div class="panel rank"><h3>Ranked highlights</h3><div class="picks">'+pick+'</div><details><summary>How scores work</summary>Up to 80 points for duration, speech density, sentence endings and hook words. Up to 20 for Whisper confidence ('+c.confidence+'% on this clip). Scores describe the original speech, not future views.</details></div>'+
 '<div class="panel display"><div class="between"><b>Live preview</b><span class="badge">9:16</span></div><div id="screen">'+phone()+'</div><small>Interface icons stay off the export</small></div>'+
 '<div class="panel stack"><div class="between"><h3>Captions</h3><button id="reset">Reset</button></div><div class="styles"></div><div class="between"><b>Words</b><small>Start / end in seconds</small></div><div class="words"></div></div></div>'+
 '<div class="panel timeline"><div class="between"><span class="line"><button id="play" aria-label="Play">'+icon('play')+'</button><b class="time" id="clock"></b></span><div class="line bounds"><label>In<input type="number" id="a" min="0" step=".01"></label><label>Out<input type="number" id="b" min="0" step=".01"></label><small id="span"></small></div></div><div class="track"><canvas width="1500" height="96"></canvas><div class="region"></div><div class="cursor"></div><button class="handle" id="left" aria-label="Trim start"></button><button class="handle" id="right" aria-label="Trim end"></button></div><div class="between"><small>Drag the blue handles to trim. Click the waveform to seek.</small><small>'+time(max)+'</small></div></div>'
 const video=$('#screen video'),track=$('.track')
 let events=[],active=-1,captionRevision=0,captionTimer,captionRequest
 function mark(){dirty=true;$('#saved').textContent='Unsaved'}
 function group(){
  // Python owns grouping and timing. Fetch one timeline per draft, not per video frame.
  const revision=++captionRevision
  clearTimeout(captionTimer)
  captionRequest?.abort()
  events=[];tick()
  captionTimer=setTimeout(async()=>{
   if(!video.isConnected)return
   const controller=new AbortController()
   captionRequest=controller
   try{
    const result=await api('/edit/'+d.id+'/'+c.n+'/captions',structuredClone(draft),'POST',controller.signal)
    if(video.isConnected&&revision===captionRevision){events=result.events;tick()}
   }catch(error){
    if(error.name!=='AbortError'&&video.isConnected&&revision===captionRevision)say(error.message)
   }
  },100)
 }
 function tick(){
  if(!video.isConnected)return
  const t=video.currentTime
  if(!video.paused&&t>=draft.b){video.pause();video.currentTime=draft.a;return}
  $('.cursor').style.left=t/max*100+'%'
  $('#clock').textContent=time(t)
  const offset=t-draft.a
  const event=t>=draft.a&&t<draft.b?events.find(entry=>entry.start<=offset&&offset<entry.end):null
  caption($('#screen .caption'),draft,event?event.words:[],event?event.highlight:-1)
  const wordIndex=event?event.word_index:-1
  if(wordIndex!==active){
   active=wordIndex;$('.word.lit')?.classList.remove('lit')
   const item=all('.word')[wordIndex]
   if(item){item.classList.add('lit');const box=$('.words');if(!box.contains(document.activeElement)&&!video.paused)box.scrollTop=item.offsetTop-box.firstChild.offsetTop-65}
  }
 }
 function sync(){
  for(const k of ['a','b']){$('#'+k).value=draft[k];$('#'+k).max=max}
  $('#left').style.left=$('.region').style.left=draft.a/max*100+'%'
  $('#right').style.left=draft.b/max*100+'%'
  $('.region').style.width=(draft.b-draft.a)/max*100+'%'
  $('#span').textContent=(draft.b-draft.a).toFixed(2)+'s selected'
  all('.word').forEach((w,i)=>w.classList.toggle('dim',draft.words[i][1]<=draft.a||draft.words[i][0]>=draft.b))
  group()
 }
 function controls(){
  styles($('#studio .styles'),draft,()=>{mark();group()})
  $('.words').innerHTML=draft.words.map(([x,y,t],i)=>'<div class="word"><input maxlength="80" aria-label="Word '+(i+1)+'" value="'+esc(t)+'"><input aria-label="Start '+(i+1)+'" type="number" min="0" step=".01" value="'+x+'"><input aria-label="End '+(i+1)+'" type="number" min="0" step=".01" value="'+y+'"></div>').join('')
  all('.word').forEach((row,i)=>{
   const [text,x,y]=row.children
   text.oninput=()=>{draft.words[i][2]=text.value;mark();group()}
   text.onfocus=()=>{video.pause();video.currentTime=draft.words[i][0]}
   x.onchange=y.onchange=()=>{
    const a=x.valueAsNumber,b=y.valueAsNumber
    if(!(a>=(draft.words[i-1]?.[0]??0)&&a<=(draft.words[i+1]?.[0]??max)&&a<b&&b<=max)){
     say('Keep words in order and within the clip.');x.value=draft.words[i][0];y.value=draft.words[i][1];return
    }
    draft.words[i]=[a,b,text.value];video.currentTime=a;mark();sync()
   }
  })
  active=-1;sync()
 }
 function trim(k,t){
  if(!Number.isFinite(t)){sync();return}
  const min=Math.min(.2,max)
  draft[k]=Number((k==='a'?Math.max(0,Math.min(draft.b-min,t)):Math.min(max,Math.max(draft.a+min,t))).toFixed(3))
  video.pause();video.currentTime=k==='a'?draft.a:Math.max(draft.a,draft.b-.05);mark();sync()
 }
 for(let k of ['a','b'])$('#'+k).onchange=e=>trim(k,e.target.valueAsNumber)
 let drag=null
 function move(e){
  const r=track.getBoundingClientRect(),t=Math.max(0,Math.min(max,(e.clientX-r.left)*max/r.width))
  if(drag==='seek')video.currentTime=t;else if(drag)trim(drag,t)
 }
 track.onpointerdown=e=>{drag=({left:'a',right:'b'})[e.target.id]||'seek';track.setPointerCapture(e.pointerId);move(e)}
 track.onpointermove=move;track.onlostpointercapture=()=>drag=null
 const toggle=()=>{
  if(!video.paused){video.pause();return}
  if(video.currentTime>=draft.b-.01||video.currentTime<draft.a)video.currentTime=draft.a
  video.play().catch(()=>say('This browser cannot play the preview. Try Safari or Chrome.'))
 }
 video.onplay=()=>{if(!video.isConnected)return;$('#play').innerHTML=icon('pause');$('#play').ariaLabel='Pause';function frame(){if(video.isConnected&&!video.paused){tick();requestAnimationFrame(frame)}}frame()}
 video.onpause=()=>{if(video.isConnected){$('#play').innerHTML=icon('play');$('#play').ariaLabel='Play'}}
 video.onseeked=()=>{if(video.isConnected)tick()}
 $('#screen').onclick=$('#play').onclick=toggle
 video.onloadedmetadata=()=>{video.currentTime=draft.a;tick()}
 video.src=c.preview
 controls()
 waveform(c.preview,$('canvas'))
 $('#reset').onclick=()=>{if(confirm('Restore the original trim, words and style for this clip?')){draft=structuredClone(c.original);controls();mark();video.currentTime=0}}
 all('.pick').forEach(b=>b.onclick=()=>openProject(d.id,Number(b.dataset.n)))
 async function save(render){
  $('#save').disabled=$('#export').disabled=true
  try{
   const snapshot=JSON.stringify(draft)
   if(render){video.pause();$('#studio').inert=true}
   await api('/edit/'+d.id+'/'+c.n,{...draft,export:render})
   if(!video.isConnected)return
   c.edit=JSON.parse(snapshot)
   dirty=JSON.stringify(draft)!==snapshot
   $('#saved').textContent=dirty?'Unsaved':'Saved'
   if(render){
    video.pause();$('#studio').innerHTML=empty('Rendering your edit…')
    $('#studio').inert=false
    await watch(d.id,c.n)
    if(!project.error)say('New MP4 ready. Open Exports to watch or download.')
   }else{say('Project saved');await refresh()}
  }finally{$('#studio').inert=false;if($('#save'))$('#save').disabled=$('#export').disabled=false}
 }
 $('#save').onclick=()=>save(false);$('#export').onclick=()=>save(true)
}
async function waveform(url,canvas){
 try{
  const buf=await (await fetch(url)).arrayBuffer()
  const audio=await new OfflineAudioContext(1,1,16000).decodeAudioData(buf)
  const data=audio.getChannelData(0),ctx=canvas.getContext('2d')
  ctx.fillStyle='#5898d9'
  for(let i=0;i<375;i++){
   let peak=0
   for(let j=Math.floor(i*data.length/375);j<(i+1)*data.length/375;j++)peak=Math.max(peak,Math.abs(data[j]))
   let h=Math.min(92,3+95*Math.sqrt(peak));ctx.fillRect(i*4,48-h/2,2,h)
  }
 }catch{canvas.title='Audio waveform unavailable. You can still seek and trim.'}
}
show('Dashboard')
refresh().then(()=>{
 const pending=library.find(d=>!d.done)
 if(location.hash==='#run'){history.replaceState(null,'','/');$('#form').requestSubmit()}
 else if(pending)watch(pending.id)
})
