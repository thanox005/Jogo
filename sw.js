/* Jogo da Memória: abre do aparelho, também sem internet. A voz já ouvida fica guardada e não baixa de novo.
   Publicou uma versão nova? Aumente o número de CASCA. */
const CASCA='jogo-v5',VOZ='jogo-voz',LETRA='jogo-letra';
const BASE=['./','voz/lista.js'],EXTRA=['manifest.webmanifest','icone-192.png','apple-touch-icon.png'];
const IMGS=["img/abacaxi.webp", "img/balao.webp", "img/banana.webp", "img/bg0.webp", "img/bg1.webp", "img/bg2.webp", "img/bg3.webp", "img/cachorro.webp", "img/cereja.webp", "img/coco.webp", "img/coruja.webp", "img/elefante.webp", "img/estrela.webp", "img/flor.webp", "img/foguete.webp", "img/galinha.webp", "img/gato.webp", "img/joaninha.webp", "img/laranja.webp", "img/leao.webp", "img/maca.webp", "img/macaco.webp", "img/melancia.webp", "img/morango.webp", "img/n-balao.webp", "img/n-estrela.webp", "img/n-flor.webp", "img/n-joaninha.webp", "img/n-maca.webp", "img/n-peixe.webp", "img/peixe.webp", "img/pera.webp", "img/porco.webp", "img/sapo.webp", "img/tartaruga.webp", "img/trofeu.webp", "img/unicornio.webp", "img/uva.webp", "img/vaca.webp"];
const novo=u=>new Request(u,{cache:'reload'});
const boa=r=>r.ok&&r.status===200&&!r.redirected; // página de login de Wi-Fi não entra
self.addEventListener('install',e=>e.waitUntil(caches.open(CASCA).then(c=>c.addAll(BASE.map(novo))).then(()=>self.skipWaiting())));
// só apaga as versões antigas da casca deste jogo: a voz guardada e os outros apps do mesmo endereço ficam
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>/^jogo-v\d+$/.test(x)&&x!==CASCA).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
async function completar(){ // um de cada vez, para não disputar a internet com o jogo
  const c=await caches.open(CASCA);
  for(const u of [...BASE,...EXTRA,...IMGS]){try{if(!await c.match(u)){const r=await fetch(u);if(boa(r))await c.put(u,r)}}catch(x){return}}
}
self.addEventListener('message',e=>{if(e.data==='completar')e.waitUntil(completar())});
async function conferir(){ // por trás, depois de abrir: o site mudou? guarda para a próxima vez
  try{
    await new Promise(r=>setTimeout(r,5000));const c=await caches.open(CASCA);
    for(const u of ['voz/lista.js','./']){
      const r=await fetch(u,{cache:'no-cache'});if(!boa(r))return;const velho=await c.match(u),t=await r.clone().text();
      if(velho&&await velho.text()===t)continue;
      if(u==='./')for(const i of IMGS){const x=await fetch(novo(i)).catch(()=>null);if(x&&boa(x))await c.put(i,x)}
      await c.put(u,r);
    }
  }catch(x){}
}
async function daCasca(e,chave){
  const c=await caches.open(CASCA),g=await c.match(chave);if(g)return g;
  const r=await fetch(e.request);if(boa(r))e.waitUntil(c.put(chave,r.clone()).catch(()=>{}));return r;
}
async function voz(e,url){
  const c=await caches.open(VOZ);let r=await c.match(url);
  if(!r){r=await fetch(url);if(!boa(r))return r;e.waitUntil(c.put(url,r.clone()).catch(()=>{}))}
  const m=/^bytes=(\d*)-(\d*)$/.exec(e.request.headers.get('range')||'');if(!m||!m[1]&&!m[2])return r;
  const b=await r.clone().arrayBuffer(),n=b.byteLength,a=m[1]?+m[1]:Math.max(0,n-m[2]),z=m[1]&&m[2]?Math.min(+m[2],n-1):n-1; // o tocador de som pede em pedaços
  if(a>z)return new Response(null,{status:416,headers:{'Content-Range':'bytes */'+n}});
  return new Response(b.slice(a,z+1),{status:206,headers:{'Content-Type':'audio/mpeg','Accept-Ranges':'bytes','Content-Length':String(z-a+1),'Content-Range':`bytes ${a}-${z}/${n}`}});
}
async function letra(u){
  const c=await caches.open(LETRA),g=await c.match(u);if(g)return g;
  const r=await fetch(u,{mode:'cors',credentials:'omit'});if(boa(r))await c.put(u,r.clone()).catch(()=>{});return r;
}
self.addEventListener('fetch',e=>{
  const q=e.request,u=new URL(q.url);if(q.method!=='GET')return;
  if(u.hostname==='fonts.googleapis.com'||u.hostname==='fonts.gstatic.com')return e.respondWith(letra(q.url).catch(()=>Response.error()));
  const raiz=new URL('./',self.location);if(u.origin!==raiz.origin||!u.pathname.startsWith(raiz.pathname))return;
  const p=u.pathname.slice(raiz.pathname.length);
  if(q.mode==='navigate'){if(p!==''&&p!=='index.html')return;e.respondWith(daCasca(e,'./'));e.waitUntil(conferir());return}
  if(/^voz\/[\w-]+\.mp3$/.test(p))return e.respondWith(voz(e,u.origin+u.pathname));
  if(BASE.includes(p)||EXTRA.includes(p)||IMGS.includes(p))e.respondWith(daCasca(e,p));
});
