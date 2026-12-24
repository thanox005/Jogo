/* Passo 1: abre o jogo e escreve em frases.json tudo o que ele pode falar.
   Uso: PW=<pasta do playwright> node ferramentas/voz/lista.cjs */
const fs=require('fs'),path=require('path'),{chromium}=require(process.env.PW||'playwright');
const raiz=path.resolve(__dirname,'../..');
const norma=t=>t.toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const chave=t=>norma(t)+(/,\s*$/.test(t)?',':'');
/* nome de cada letra como se fala; sozinha, "E" sairia "i" e "O" sairia "u" */
const LETRAS={A:'á',E:'é',F:'éfe',L:'éle',M:'ême',N:'êne',O:'ó',R:'érre',S:'ésse'},letra=l=>`Letra ${LETRAS[l]||l}`;
const fem=n=>n===1?'uma':n===2?'duas':n>20&&n%10===1?`${n-1} e uma`:n>20&&n%10===2?`${n-2} e duas`:n;
(async()=>{
 const b=await chromium.launch(),p=await b.newPage();
 /* o código do jogo fica dentro de um bloco { }: a função de leitura entra antes de ele fechar */
 const html=fs.readFileSync(raiz+'/index.html','utf8').replace(/\n}\n<\/script>\s*<\/body>/,'\nwindow.leFalas=()=>({TEMAS,FIGS,MUNDOS,N});$&');
 await p.route('http://jogo/**',r=>r.request().url()==='http://jogo/'?r.fulfill({contentType:'text/html; charset=utf-8',body:html}):r.abort());
 await p.goto('http://jogo/');
 const d=await p.evaluate(()=>{const {TEMAS,FIGS,MUNDOS,N}=leFalas();return{
  itens:[...Object.values(TEMAS).flat(),...FIGS].map(i=>({n:i.n,f:i.f,l:i.l,par:i.par&&i.par.n})),
  mundos:MUNDOS.map(m=>m.n),fases:MUNDOS.flatMap(m=>m.fases||[]),N,
  chips:[...document.querySelectorAll('#temas .chip')].map(e=>e.textContent)}});
 await b.close();
 const m=new Map(),r=(k,t,dizer)=>{if(k&&!m.has(k))m.set(k,dizer||t)};
 const fala=(t,dizer)=>t&&r(chave(t),t.replace(/[^\p{L}\p{N}\p{P} ]/gu,'').trim(),dizer);
 const nome=t=>fala(t,t+(/[.!?]$/.test(t)?'':'.'));
 for(const i of d.itens){nome(i.n);
  fala(i.f,/^[A-Z] de /.test(i.f||'')?i.f.replace(/^([A-Z]) de /,(_,l)=>letra(l)+', de '):undefined);if(i.par)nome(i.par);if(i.l)r(norma(i.l),i.l,letra(i.l)+'.')}
 [...d.mundos,...d.fases,...d.chips.map(t=>t.replace(/[^\p{L} ]/gu,'').trim()),'Sombra','Modo Secreto','Carta'].forEach(nome);
 for(let i=1;i<=d.N;i++){
  fala(`Fase ${i}.`);fala(`Vença a fase ${i} para ganhar esta figurinha.`);
  fala(`Seu álbum tem ${i} ${i===1?'figurinha':'figurinhas'}.`,`Seu álbum tem ${fem(i)} ${i===1?'figurinha':'figurinhas'}.`);
  if(i%5===0)fala(`Termine a fase ${i} para abrir este mundo.`);
 }
 for(let i=2;i<=15;i++)fala(`Faltam ${i} minutos para a coruja descansar.`);
 fs.readFileSync(__dirname+'/frases.txt','utf8').split('\n').map(s=>s.trim()).filter(s=>s&&!s.startsWith('#')).forEach(s=>fala(s));
 const c=JSON.parse(fs.readFileSync(__dirname+'/falas-coruja.json','utf8'));
 c.coruja.forEach(t=>fala(t));
 for(const t of c.raposa)r('raposa|'+chave(t),t);
 const o=[...m].map(([k,t])=>({k,t}));fs.writeFileSync(__dirname+'/frases.json',JSON.stringify(o,null,0));
 console.log(o.length,'frases',o.reduce((a,x)=>a+x.t.length,0),'letras');
})();
