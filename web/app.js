const el=(tag,props={},...kids)=>{const e=Object.assign(document.createElement(tag),props);e.append(...kids);return e};
const b64=buf=>btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js');
// On GitHub Pages (name.github.io/repo) the repo is known from the address.
const repo=location.hostname.endsWith('.github.io')?location.hostname.split('.')[0]+'/'+location.pathname.split('/')[1]:null;

function card(v){
  const file=`videos/${v.id}.mp4`;
  const ok=el('input',{type:'checkbox'});
  const save=el('button',{textContent:'⬇ Download video',disabled:true});
  ok.onchange=()=>save.disabled=!ok.checked;
  save.onclick=async()=>{
    const name=`futurebyte-${v.id}.mp4`;
    if(/iPhone|iPad/.test(navigator.userAgent)&&navigator.canShare){
      save.textContent='Preparing…';
      const f=new File([await (await fetch(file)).blob()],name,{type:'video/mp4'});
      const btn=el('button',{textContent:'📲 Save to Photos (tap, then Save Video)',onclick:()=>navigator.share({files:[f]}).catch(()=>{})});
      save.replaceWith(btn);
    }else el('a',{href:file,download:name}).click();
  };
  const text=`${v.title}\n\n${v.description}\n\nSources:\n${v.sources.join('\n')}`;
  const vote=(w,label)=>repo?el('a',{className:'b',textContent:label,target:'_blank',href:`https://github.com/${repo}/issues/new?title=${encodeURIComponent(`feedback ${v.id} ${w}`)}&body=ok`}):'';
  const pin=el('textarea',{value:v.pinned||''});
  const kind=v.kind==='weekly'?'📅 Weekly video (wide)':v.kind==='short'?'⚡ 60-second Short':'🎬 2-minute Short';
  return el('article',{},el('small',{textContent:kind+(v.seconds?` • ${v.seconds}s`:'')+(v.voice?` • ${v.voice} voice`:'')}),el('h3',{textContent:v.title}),
    el('video',{src:file,poster:`videos/${v.id}.jpg`,controls:true,playsInline:true,preload:'none'}),
    el('details',{},el('summary',{textContent:'Script and sources (check before uploading)'}),
      el('ul',{},...v.script.map(s=>el('li',{textContent:s}))),
      ...v.sources.filter(u=>u.startsWith('https://')).map(u=>el('p',{},el('a',{href:u,target:'_blank',rel:'noopener',textContent:new URL(u).hostname})))),
    el('label',{},ok,' I watched it and checked the facts'),el('br'),save,
    el('a',{className:'b',textContent:'🖼 Poster',href:`videos/${v.id}.jpg`,download:`poster-${v.id}.jpg`}),
    el('button',{textContent:'📋 Copy title and description',onclick:()=>navigator.clipboard.writeText(text)}),
    el('details',{},el('summary',{textContent:'💬 Pinned comment (add your own opinion)'}),pin,
      el('button',{textContent:'Copy comment',onclick:()=>navigator.clipboard.writeText(pin.value)})),
    el('p',{},vote('good','👍 Good style'),vote('bad','👎 Improve')));
}
fetch('videos.json',{cache:'no-store'}).then(r=>r.json()).then(v=>list.replaceChildren(...v.map(card)))
  .catch(()=>list.textContent='No videos yet. Run the "Make video" workflow once.');

push.onclick=async()=>{
  try{
    if(!('PushManager' in window))return alert('On iPhone: Share → Add to Home Screen, then open the app from that icon.');
    if(await Notification.requestPermission()!=='granted')return alert('Notifications were not allowed.');
    const keys=await crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},true,['sign']);
    const pub=await crypto.subtle.exportKey('raw',keys.publicKey);
    const jwk=await crypto.subtle.exportKey('jwk',keys.privateKey);
    const reg=await navigator.serviceWorker.ready;
    await (await reg.pushManager.getSubscription())?.unsubscribe();
    const sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:pub});
    cfg.value=JSON.stringify({privateKey:jwk.d,subscription:sub.toJSON()});setup.hidden=false;
  }catch(e){alert('Could not turn on notifications: '+e.message)}
};
copy.onclick=()=>navigator.clipboard.writeText(cfg.value);
