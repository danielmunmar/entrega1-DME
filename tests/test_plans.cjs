const {JSDOM}=require('jsdom');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const path=require('node:path');
const root=process.cwd();
function boot(raw){
 const d=new JSDOM(fs.readFileSync(path.join(root,'web/index.html'),'utf8'),{url:'http://localhost:8004/',runScripts:'outside-only'});
 if(raw!==undefined)d.window.localStorage.setItem('vtm.plans.v1',raw);
 d.window.eval(fs.readFileSync(path.join(root,'web/plans.js'),'utf8'));
 return d;
}
const item={id:'1',nombre:'Plan de prueba',fecha:'2099-01-01',municipio:'Madrid',direccion:'Calle Uno'};
let d=boot('broken');let w=d.window;
assert.equal(w.document.querySelector('#plans-count').textContent,'0');
let b=w.VTMPlans.button(item,'event');w.document.body.append(b);b.click();
assert.equal(w.document.querySelector('#plans-count').textContent,'1');assert.equal(b.getAttribute('aria-pressed'),'true');
const persisted=w.localStorage.getItem('vtm.plans.v1');d.window.close();
d=boot(persisted);w=d.window;assert.equal(w.document.querySelectorAll('.saved-card').length,1);
b=w.VTMPlans.button(item,'event');w.document.body.append(b);assert.equal(b.getAttribute('aria-pressed'),'true');b.click();assert.equal(w.document.querySelector('#plans-count').textContent,'0');
const place={nombre:'Centro',municipio:'Madrid'};w.VTMPlans.button(place,'place').click();
w.VTMPlans.button({...item,id:'past',fecha:'2020-01-01'},'event').click();assert.equal(w.document.querySelectorAll('.saved-past').length,1);
assert.equal(w.document.querySelectorAll('.saved-group').length,2);
assert.equal(w.VTMPlans.button({...item,fecha:'2026-02-30'},'event').disabled,true);
w.document.querySelector('.saved-actions button').click();assert.equal(w.document.querySelector('#plans-count').textContent,'1');d.window.close();
d=boot(JSON.stringify([{kind:'event',...item},{kind:'event',...item},null,{}, {kind:'place',nombre:'<img src=x onerror=alert(1)>'}]));w=d.window;assert.equal(w.document.querySelector('#plans-count').textContent,'2');assert.equal(w.document.querySelectorAll('#saved-plans-list img').length,0);
w.HTMLCanvasElement.prototype.getContext=()=>null;
w.Storage.prototype.setItem=function(){throw Error('quota');};w.VTMPlans.button(place,'place').click();assert.equal(w.document.querySelector('#plans-count').textContent,'2');d.window.close();
console.log('Saved plan checks passed: persistence, duplicate prevention, remove, past grouping, malformed storage, escaping and storage failure.');

// Full navigation and catalogue integration with a deterministic, future event fixture.
(async()=>{
 const d=boot(); const w=d.window;
 const event={...item,hora_inicio:'11:00',hora_fin:'12:00',categoria:'cultura',descripcion:'Actividad de prueba',centro:'Centro',score:80,reasons:['intereses'],intereses_lista:['cultura'],provenance:[]};
 w.fetch=async url=>({ok:true,json:async()=> url==='/api/options'?{municipios_con_eventos:['Madrid'],municipios_solo_anuales:[],intereses:['cultura'],today:'2099-01-01'}:url.startsWith('/api/places')?{places:[{...place,id:'p',tipo:'Centro municipal de mayores'}]}:url.startsWith('/api/workshops')?{count:0,workshops:[]}:url.startsWith('/api/activities')?{activities:[]}: {recommendations:[event],additional_matches:[],count:1,semana_inicio:'2099-01-01'}}) ;
 w.eval(fs.readFileSync(path.join(root,'web/centre-ui.js'),'utf8'));
 w.eval(fs.readFileSync(path.join(root,'web/app.js'),'utf8'));
 const wait=async fn=>{for(let i=0;i<100;i++){if(fn())return;await new Promise(r=>setTimeout(r,10));}throw Error('UI timeout');};
 await wait(()=>w.document.querySelector('#municipio').options.length>1);
 const q=s=>w.document.querySelector(s);
 q('#municipio').value='Madrid';q('#municipio').dispatchEvent(new w.Event('change',{bubbles:true}));
 await wait(()=>q('#place-cards .save-plan'));
 q('#place-cards .save-plan').click();q('.header-plans').click();assert.equal(q('#plans-view').hidden,false);assert.equal(q('#activities-view').hidden,true);await wait(()=>w.location.hash==='#my-plans');
 q('[data-view="activities"]').click();q('#intereses input').checked=true;
 q('#planner-form').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));await wait(()=>q('#cards .save-plan'));
 q('#cards .save-plan').click();q('.header-plans').click();assert.equal(q('#plans-count').textContent,'2');assert.equal(w.document.querySelectorAll('.saved-card').length,2);
 d.window.close();console.log('Catalogue integration passed: save event/place, navigation and count.');
})().catch(e=>{console.error(e);process.exitCode=1;});
