'use strict';
const $=id=>document.getElementById(id);
let lastPlan,lastTerritory,planRequest=0;
function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
async function api(url,options){const r=await fetch(url,options);const d=await r.json();if(!r.ok)throw Error(d.error||'Error del servidor');return d;}
function download(name,text,type){const u=URL.createObjectURL(new Blob([text],{type}));const a=node('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}
function dateString(d){return new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Madrid'}).format(d);}
function datePlus(raw,n){const d=new Date(raw+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);}
const today=dateString(new Date());$('start').value=today;$('start').min=today;$('from').value=today;$('until').value=datePlus(today,30);
function safeLink(url,label){try{const u=new URL(url);if(!['https:','http:'].includes(u.protocol))return node('span',label);const a=node('a',label);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';return a;}catch{return node('span',label);}}
function updateOptionHints(){
 const start=new Date($('start').value+'T12:00:00');$('start-readable').textContent=Number.isNaN(start.getTime())?'':new Intl.DateTimeFormat('es-ES',{weekday:'long',day:'numeric',month:'long'}).format(start);
 $('distance-hint').textContent=$('distance-mode').value==='walking'?'La distancia se calcula por el camino a pie. Los minutos son orientativos.':'Has elegido distancia en línea recta. El camino por las calles puede ser más largo.';
 const count=Number($('step-free').checked)+Number($('accessible').checked)+Number($('free').checked)+Number($('moment').value!=='cualquiera')+Number($('daily').value!=='2')+Number($('distance-mode').value!=='walking')+Number(document.querySelectorAll('#interests input:checked').length>0);
 $('extra-filter-summary').textContent=count?`${count} ${count===1?'opción elegida':'opciones elegidas'}`:'Opcional';
}
$('preferences').addEventListener('change',updateOptionHints);
function invalidatePlan(){
 const hadResults=!$('plan-results').hidden;
 planRequest++;lastPlan=null;$('plan-results').hidden=true;clearPlanMap();
 $('create-plan').disabled=false;$('create-plan').textContent='Buscar mi plan semanal';
 if(hadResults){$('options-note').hidden=false;$('options-note').textContent='Has cambiado las opciones. Pulsa «Buscar mi plan semanal» para actualizar el resultado.';}
}
$('preferences').addEventListener('change',event=>{const refresh=event.target.id==='audience'&&!!lastPlan;invalidatePlan();if(refresh)$('preferences').requestSubmit();});
let locationRequest=0;
function clearLocation(){
 $('lat').value='';$('lon').value='';$('selected-location').hidden=true;
 $('locations').replaceChildren();locationRequest++;invalidatePlan();
}
$('address').addEventListener('input',clearLocation);
for(const id of ['lat','lon'])$(id).addEventListener('input',()=>{
 $('selected-location').hidden=true;invalidatePlan();
});
$('search').addEventListener('submit',async e=>{
 e.preventDefault();const button=e.submitter||e.currentTarget.querySelector('button');
 const token=++locationRequest;button.disabled=true;$('locations').textContent='Buscando tu dirección…';
 $('lat').value='';$('lon').value='';$('selected-location').hidden=true;invalidatePlan();
 try{
  const result=await api('/api/geocode?q='+encodeURIComponent($('address').value));
  if(token!==locationRequest)return;
  $('locations').replaceChildren();
  if(!result.data?.length){
   const message=result.status==='unavailable'?'No podemos buscar direcciones ahora. Vuelve a intentarlo dentro de un momento.':'No hemos encontrado esa dirección y ese número. Prueba con el nombre de la calle, sin el número, o con una plaza o un centro cercano.';
   $('locations').append(node('p',message,'warning'));return;
  }
  $('locations').append(node('p','¿Cuál de estas direcciones es la tuya? Revisa también el número.'));
  if(result.status==='stale')$('locations').append(node('p','Estos resultados son de una consulta anterior. Revisa la dirección antes de elegir.','warning'));
  for(const candidate of result.data){
   const choice=node('button',undefined,'location-choice');choice.type='button';
   choice.append(node('strong',candidate.label),node('span',candidate.approximate?'Elegir este lugar aproximado':'Elegir esta dirección'));
   choice.onclick=()=>{
    $('lat').value=candidate.lat;$('lon').value=candidate.lon;
    $('selected-location').textContent='Saldrás desde: '+candidate.label+(candidate.approximate?' (ubicación aproximada)':'');
    $('selected-location').hidden=false;$('locations').replaceChildren();$('manual-location').open=false;
    $('start').focus();
   };
   $('locations').append(choice);
  }
 }catch(error){if(token===locationRequest)$('locations').replaceChildren(node('p','No hemos podido buscar la dirección. Comprueba tu conexión y vuelve a intentarlo.','warning'));}
 finally{button.disabled=false;}
});
function activity(row){
 const box=node('div',undefined,'activity');
 const audienceLabels={mayores:'Público: Mayores',general:'Público: General',no_especificado:'Público: No especificado'};const audience=Object.hasOwn(audienceLabels,row.publico_objetivo)?row.publico_objetivo:'no_especificado';
 const badge=node('p',audienceLabels[audience],'audience-badge audience-'+audience);badge.dataset.audience=audience;
 box.append(node('h4',row.nombre),badge,node('p',row.hora_inicio+(row.hora_fin?'–'+row.hora_fin:' · Hora de fin sin indicar'),'activity-time'),node('p',row.centro||row.direccion));
 if(row.direccion&&row.centro)box.append(node('p',row.direccion,'muted'));
 box.append(node('p',`${row.distance_km} km${row.distance_mode==='walking'?` a pie · unos ${row.walking_minutes} min`:' en línea recta'}`));
 if(audience==='no_especificado')box.append(node('p','Pregunta al centro si puedes participar.','audience-note'));
 const access=row.step_free_access;box.append(node('p',access?.confirmed?'Entrada sin escalones: indicada expresamente en la información publicada.':'Entrada sin escalones: sin confirmar. Pregunta al centro antes de ir.','access-note'));if(access?.evidence)box.append(node('p',access.evidence,'muted'));
 box.append(safeLink(row.url_fuente,'Ver información e inscripción'));
 const transit=window.VTMTravel?.panel(row,lastPlan?.origin);if(transit)box.append(transit);
 if(row.distance_mode==='walking'){
  const button=node('button','Ver cómo llegar a pie','route-button');button.type='button';button.onclick=()=>showWalkingRoute(row,button);box.append(button);
 }
 const warnings=(row.warnings||[]).filter(w=>!w.startsWith('No se indica para qué edades')&&!w.startsWith('La fuente no especifica el público'));
 if(warnings.length){const details=node('details',undefined,'activity-notes');details.append(node('summary','Qué debes confirmar antes de ir'));for(const warning of warnings)details.append(node('p',warning));box.append(details);}
 return box;
}
function emptyResults(plan){
 const dest=$('empty-help');dest.replaceChildren();dest.hidden=plan.count>0;if(plan.count)return;
 const counts=plan.search_counts||{},mode=plan.distance_mode;
 let reason='No hemos encontrado actividades con estas opciones. Puedes cambiar la fecha o ampliar la distancia.';
 let filter;
 if(mode==='walking'&&!['live','cache'].includes(plan.services?.walking?.status)){
  reason='Ahora no podemos comprobar los caminos a pie. Puedes volver a intentarlo o buscar por distancia en línea recta.';filter='routing';
 }else if(counts.week===0){reason='No hay actividades publicadas con hora conocida para esta semana. Prueba otra fecha.';filter='date';}
 else if(counts.location===0){reason='Las actividades de esta semana no tienen una ubicación que podamos comprobar. Prueba otra fecha.';filter='date';}
 else if(counts.distance===0){reason='No hemos encontrado actividades dentro de la distancia elegida. Puedes ampliar la búsqueda.';filter='distance';}
 else if(counts.audience===0){reason='Hay actividades cerca, pero ninguna coincide con el público que has elegido. Puedes ver todas las actividades.';filter='audience';}
 else if(counts.accessibility===0){reason='No hay actividades cercanas que indiquen accesibilidad. No significa que no sean accesibles: falta esa información. Puedes probar otra fecha o consultar el centro de mayores.';filter='date';}
 else if(counts.step_free===0){reason='No tenemos confirmación expresa de entradas sin escalones para estas actividades. No damos ese acceso por supuesto. Consulta al centro antes de ir o prueba otra fecha.';filter='date';}
 else if(counts.price===0){reason='No hay actividades que indiquen que son gratuitas con las demás opciones elegidas.';filter='price';}
 else if(counts.interests===0){reason='Hay actividades disponibles, pero no de los tipos que has marcado.';filter='interests';}
 else if(counts.time===0){reason='Hay actividades disponibles, pero no en el horario elegido.';filter='time';}
 else if(counts.weather>0){reason='Las actividades que coincidían se han descartado por el tiempo o el aire. Puedes consultar los motivos o probar otra semana.';filter='weather';}
 dest.append(node('h3','Podemos probar otra búsqueda'),node('p',reason));
 const actions=node('div',undefined,'empty-actions');
 const add=(label,change)=>{const button=node('button',label);button.type='button';button.onclick=()=>{change();$('preferences').requestSubmit();};actions.append(button);};
 if(filter==='routing'){add('Volver a intentarlo',()=>{});add('Buscar en línea recta',()=>{$('distance-mode').value='straight';});}
 if(filter==='audience')add('Ver todas las actividades',()=>{$('audience').value='todos';});
 if(filter==='price')add('Ver también actividades de pago',()=>{$('free').checked=false;});
 if(filter==='interests')add('Ver todos los tipos de actividad',()=>document.querySelectorAll('#interests input').forEach(i=>i.checked=false));
 if(filter==='time')add('Buscar mañana y tarde',()=>{$('moment').value='cualquiera';});
 if(filter==='distance'||(!filter)){
  const next=[3,5,10,30].find(v=>v>Number($('radius').value));if(next)add(`Ampliar la búsqueda a ${next} km`,()=>{$('radius').value=String(next);});
 }
 const date=node('button','Elegir otra fecha','secondary-action');date.type='button';date.onclick=()=>{$('start').scrollIntoView({block:'center'});$('start').focus();};actions.append(date);
 if(filter==='weather'){const show=node('button','Ver por qué se han descartado','secondary-action');show.type='button';show.onclick=()=>{$('excluded-details').open=true;$('excluded-details').scrollIntoView({block:'start'});};actions.append(show);}
 dest.append(actions,node('p','Solo cambiamos las opciones cuando pulsas uno de estos botones.','muted'));
}
function renderServices(plan){
 const dest=$('services');dest.replaceChildren(node('h3','El tiempo para tu semana'));
 dest.firstChild.id='weather-title';
 const cards=node('div',undefined,'service-cards');const details=node('details',undefined,'weather-details');details.append(node('summary','Ver la previsión por días y los avisos'));const summary=[];
 const states={live:'Actualizado',cache:'Datos vigentes',stale:'Datos caducados',unavailable:'No disponible'};
 const labels={weather:'Previsión AEMET',alerts:'Avisos AEMET',air:'Calidad del aire',walking:'Recorridos a pie'};
 for(const name of (plan.distance_mode==='walking'?['weather','alerts','air','walking']:['weather','alerts','air'])){
  const service=plan.services?.[name];
  const card=node('div',undefined,'service-card');
  const usable=['live','cache'].includes(service?.status);
  summary.push(labels[name]+': '+(states[service?.status]||'No disponible'));
  card.append(node('strong',labels[name]),node('span',states[service?.status]||'No disponible',usable?'service-state available':'service-state pending'));
  if(name==='weather')card.append(node('p',usable?'Lluvia y temperatura previstas para Madrid.':'No se ha podido verificar la previsión para tu plan.'));
  if(name==='alerts')card.append(node('p',usable?'Consulta realizada. Los avisos se comprueban según la zona y la hora de cada actividad.':'No se han podido verificar los avisos meteorológicos.'));
  if(name==='walking')card.append(node('p',usable?'Distancias calculadas por calles y caminos. Los minutos son orientativos.':'No se pueden verificar los recorridos a pie. Reintenta o elige distancia en línea recta.'));
  if(name==='air')card.append(node('p',usable?'Mediciones municipales recientes; solo se aplican a hoy.':'Sin mediciones recientes disponibles.'));
  if(service?.retrieved_at){const d=new Date(service.retrieved_at);if(!Number.isNaN(d.getTime()))card.append(node('small','Consultado: '+new Intl.DateTimeFormat('es-ES',{dateStyle:'short',timeStyle:'short',timeZone:'Europe/Madrid'}).format(d)));}
  cards.append(card);
 }
 dest.append(node('p',summary.join(' · '),'weather-summary'));details.append(cards);dest.append(details);
 const days=(plan.services?.weather?.data?.days||[]).filter(d=>plan.days.some(day=>day.date===d.date));
 if(days.length&&['live','cache'].includes(plan.services?.weather?.status)){
  const forecast=node('div',undefined,'forecast-days');
  for(const day of days){const card=node('div',undefined,'forecast-day');card.append(node('strong',new Intl.DateTimeFormat('es-ES',{weekday:'short',day:'numeric',month:'short'}).format(new Date(day.date+'T12:00:00'))),node('span',day.temperature_max==null?'Máxima sin datos':`Máxima ${day.temperature_max} °C`),node('span',day.rain_probability==null?'Lluvia sin datos':`Lluvia ${day.rain_probability} %`));forecast.append(card);}
  details.append(forecast,node('p','Previsión municipal de Madrid. La probabilidad de lluvia muestra el máximo diario publicado.','muted'));
 }else if(['live','cache'].includes(plan.services?.weather?.status))dest.append(node('p','AEMET todavía no ofrece previsión para las fechas de este plan.','warning'));
}
$('preferences').addEventListener('submit',async event=>{
 event.preventDefault();
 if(!$('lat').value||!$('lon').value){
  $('locations').replaceChildren(node('p','Primero busca tu dirección y elige una de las opciones.','warning'));
  $('address').focus();$('address').scrollIntoView({block:'center'});return;
 }
 updateOptionHints();const request=++planRequest;const button=$('create-plan');button.disabled=true;$('options-note').hidden=true;button.textContent='Buscando tu plan…';
 $('plan-results').hidden=false;$('plan-status').textContent='Estamos buscando actividades y comprobando los recorridos y el tiempo. Puede tardar un momento.';
 $('empty-help').hidden=true;$('weather-change-note').hidden=true;$('week').replaceChildren();clearPlanMap();$('centre').replaceChildren();$('services').replaceChildren();$('excluded').replaceChildren();$('export-plan').hidden=true;
 try{
  const body={lat:Number($('lat').value),lon:Number($('lon').value),radio_km:Number($('radius').value),modo_distancia:$('distance-mode').value,publico:$('audience').value,semana_inicio:$('start').value,por_dia:Number($('daily').value),momento:$('moment').value,intereses:[...document.querySelectorAll('#interests input:checked')].map(i=>i.value),solo_accesibles:$('accessible').checked,solo_sin_escalones:$('step-free').checked,solo_gratuitas:$('free').checked};
  const plan=await api('/api/weekly-plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(request!==planRequest)return;lastPlan=plan;
  $('plan-status').textContent=plan.count?`Hemos encontrado ${plan.count} ${plan.count===1?'actividad':'actividades'} para tu semana. Los días sin propuestas quedan libres.`:'No hay actividades con las opciones elegidas.';
  $('applied-audience').textContent='Estás viendo: '+({todos:'todas las actividades',mayores:'solo actividades dirigidas a mayores',general:'solo actividades de público general'}[body.publico]||'todas las actividades');
  emptyResults(plan);renderServices(plan);
  if(plan.nearest_centre){
   const centre=plan.nearest_centre;
   $('centre').append(node('h3','Tu centro de mayores más cercano'),node('p',centre.nombre),node('p',centre.direccion),node('p',`${centre.distance_km} km${centre.distance_mode==='walking'?` a pie · unos ${centre.walking_minutes} min`:' en línea recta'}`),safeLink(centre.url_fuente,'Consultar el centro'));
   if(centre.distance_mode==='walking'){const route=node('button','Ver cómo llegar al centro','route-button');route.type='button';route.onclick=()=>showWalkingRoute(centre,route);$('centre').append(route);}const transit=window.VTMTravel?.panel(centre,plan.origin);if(transit)$('centre').append(transit);$('centre').append(node('p',centre.step_free_access?.confirmed?'Entrada sin escalones: indicada expresamente.':'Entrada sin escalones: sin confirmar. Consulta al centro antes de ir.','access-note'));
  }else if(body.solo_sin_escalones){
   $('centre').append(node('p','No hemos encontrado un centro de mayores que cumpla las opciones elegidas y tenga una entrada sin escalones confirmada.','access-note'));
  }
  for(const day of plan.days){const box=node('article',undefined,'day');box.append(node('h3',new Intl.DateTimeFormat('es-ES',{weekday:'long',day:'numeric',month:'short'}).format(new Date(day.date+'T12:00:00'))));if(!day.activities.length)box.append(node('p','Día libre: no hay actividades con lo que has elegido.'));day.activities.forEach(row=>box.append(activity(row)));$('week').append(box);}
  for(const row of plan.excluded){const box=activity(row);box.append(node('p',row.exclusion_reasons.join('; ')));for(const alternative of row.indoor_alternatives||[])box.append(node('p',`En tu plan para ese día: ${alternative.nombre}, a las ${alternative.hora_inicio}, en interior.`,'weather-alternative'));$('excluded').append(box);}
  $('excluded-details').hidden=!plan.excluded.length;
  if(plan.excluded.some(row=>row.indoor_alternatives?.length)){const note=$('weather-change-note');note.hidden=false;note.replaceChildren(node('p','Hemos descartado actividades por el tiempo o el aire. Tu plan incluye alternativas en interior para algunos de esos días.'));const button=node('button','Ver las actividades y sus alternativas','secondary-action');button.type='button';button.onclick=()=>{$('excluded-details').open=true;$('excluded-details').scrollIntoView({block:'start'});};note.append(button);}
  renderPlanMap(plan);$('export-plan').hidden=false;
 }catch(error){
  if(request!==planRequest)return;
  $('plan-status').textContent=error.message;$('empty-help').hidden=false;$('empty-help').replaceChildren(node('p','No hemos podido preparar el plan. Revisa la ubicación y vuelve a pulsar «Buscar mi plan semanal».'));
 }finally{if(request!==planRequest)return;button.disabled=false;button.textContent='Buscar mi plan semanal';$('plan-results').focus({preventScroll:true});$('plan-results').scrollIntoView({block:'start',behavior:window.matchMedia?.('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});}
});
$('export-plan').onclick=()=>download('plan-semanal.json',JSON.stringify(lastPlan,null,2),'application/json');
const NS='http://www.w3.org/2000/svg';function svgEl(tag,attrs){const e=document.createElementNS(NS,tag);for(const[k,v]of Object.entries(attrs))e.setAttribute(k,v);return e;}
function project(points){const xs=points.map(p=>p[0]*Math.cos(40.4*Math.PI/180)),ys=points.map(p=>-p[1]);const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys),scale=Math.min(820/(maxX-minX||.01),470/(maxY-minY||.01));return p=>[40+(p[0]*Math.cos(40.4*Math.PI/180)-minX)*scale,30+(-p[1]-minY)*scale];}
let planMap,walkingLayer;
function clearPlanMap(){if(planMap){planMap.remove();planMap=null;}walkingLayer=null;$('plan-map').replaceChildren();}
function renderPlanMap(p){
 clearPlanMap();
 const dest=$('plan-map');
 dest.append(node('h3','Tu semana sobre el mapa'));
 const intro=node('p','Pulsa un marcador para ver el lugar y sus actividades. Puedes ampliar el mapa con + y −.','muted');
 const canvas=node('div',undefined,'street-map');canvas.id='weekly-street-map';canvas.setAttribute('aria-label','Mapa de calles con tu ubicación, actividades y centro de mayores');
 const status=node('p','Cargando las calles…','muted');status.setAttribute('role','status');
 dest.append(intro,canvas,status);
 if(!window.L){canvas.hidden=true;status.textContent='No se pudo cargar el mapa. Las direcciones y fichas siguen disponibles debajo.';return;}
 const map=planMap=L.map(canvas,{scrollWheelZoom:false,zoomAnimation:false});
 const tiles=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
  maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
 }).addTo(map);
 tiles.on('tileerror',()=>{status.textContent='No se pudieron cargar algunas calles. Comprueba tu conexión a Internet.';status.className='warning';});
 tiles.on('load',()=>{const loaded=[...canvas.querySelectorAll('.leaflet-tile')].some(i=>i.complete&&i.naturalWidth>0);if(loaded){status.textContent='Pulsa «Ver cómo llegar a pie» en una actividad para ver el camino. Los tiempos son orientativos.';status.className='muted';}});
 const groups=new Map();
 const add=(r,kind,date)=>{const lat=Number(r.latitud),lon=Number(r.longitud);if(!Number.isFinite(lat)||!Number.isFinite(lon)||r.latitud===''||r.longitud==='')return;const key=`${kind}:${lat}:${lon}`;if(!groups.has(key))groups.set(key,{lat,lon,kind,items:[]});groups.get(key).items.push({...r,date});};
 add({latitud:p.origin.lat,longitud:p.origin.lon,nombre:'Tu ubicación'},'origin');
 for(const d of p.days)for(const r of d.activities)add(r,'activity',d.date);
 if(p.nearest_centre)add(p.nearest_centre,'centre');
 let number=0;
 const legend=node('div',undefined,'map-legend');
 for(const[kind,text]of [['origin','Tu ubicación'],['activity','Actividades'],['centre','Centro de mayores']]){const item=node('span',undefined,'map-legend-item');item.append(node('span','',`map-dot ${kind}`),document.createTextNode(text));legend.append(item);}
 const bounds=[];
 for(const g of groups.values()){
  const label=g.kind==='origin'?'Casa':g.kind==='centre'?'Centro':String(++number);
  const popup=node('div',undefined,'map-popup');
  for(const r of g.items){const entry=node('div');entry.append(node('strong',r.nombre));if(r.date)entry.append(node('p',new Intl.DateTimeFormat('es-ES',{weekday:'long',day:'numeric',month:'long'}).format(new Date(r.date+'T12:00:00'))+' · '+r.hora_inicio));if(r.direccion)entry.append(node('p',r.direccion));if(r.url_fuente)entry.append(safeLink(r.url_fuente,'Ver información de la actividad'));popup.append(entry);}
  const icon=L.divIcon({className:'map-marker-shell',html:`<span class="map-pin ${g.kind}">${label}</span>`,iconSize:[g.kind==='activity'?30:48,36],iconAnchor:[g.kind==='activity'?15:24,36],popupAnchor:[0,-36]});
  L.marker([g.lat,g.lon],{icon,riseOnHover:true,title:g.items.map(r=>r.nombre).join(' · '),alt:g.items.map(r=>r.nombre).join(' · '),zIndexOffset:g.kind==='origin'?1000:g.kind==='centre'?500:0}).addTo(map).bindPopup(popup,{maxWidth:300});
  bounds.push([g.lat,g.lon]);
 }
 if(bounds.length)map.fitBounds(bounds,{padding:[48,48],maxZoom:16,animate:false});else map.setView([p.origin.lat,p.origin.lon],14);
 dest.append(legend);
 const reset=node('button','Ver todos los lugares','map-reset');reset.type='button';reset.onclick=()=>{if(bounds.length)map.fitBounds(bounds,{padding:[48,48],maxZoom:16,animate:false});};dest.append(reset);
 requestAnimationFrame(()=>{if(planMap===map)map.invalidateSize({pan:false});});
}

async function showWalkingRoute(row,button){
 if(!planMap||!lastPlan)return;
 const map=planMap,origin=lastPlan.origin;
 button.disabled=true;const label=button.textContent;button.textContent='Calculando recorrido…';
 try{
  const query=new URLSearchParams({lat:origin.lat,lon:origin.lon,dest_lat:row.latitud,dest_lon:row.longitud});
  const result=await api('/api/walking-route?'+query);
  if(planMap!==map)return;
  if(!['live','cache'].includes(result.status)||!result.data?.geometry)throw Error('No se pudo obtener el recorrido. Vuelve a intentarlo.');
  if(walkingLayer)map.removeLayer(walkingLayer);
  walkingLayer=L.geoJSON(result.data.geometry,{style:{color:'#146b50',weight:5,opacity:.85}}).addTo(map);
  map.fitBounds(walkingLayer.getBounds(),{padding:[40,40],animate:false});
  $('plan-map').scrollIntoView({behavior:'smooth',block:'start'});
  button.textContent=`${result.data.distance_km.toFixed(2)} km a pie · unos ${result.data.duration_minutes} min`;
 }catch(error){button.textContent=error.message;}finally{button.disabled=false;if(planMap!==map)button.textContent=label;}
}

function nodeSvgTitle(text){const t=svgEl('title',{});t.textContent=text;return t;}
function metricValue(r){return r[$('metric').value];}
function renderTerritory(){const d=lastTerritory;$('districts').replaceChildren();for(const r of d.districts){const tr=node('tr');for(const k of ['distrito','actividades','centros','mayores_65','mayores_solos_65','actividades_por_1000','centros_por_1000','indice_necesidad'])tr.append(node('td',r[k]??'Sin datos'));$('districts').append(tr);}$('method').textContent=d.method+' Fechas: padrón '+(d.demographics_dates?.padron.join(', ')||'pendiente')+'; mayores solos '+(d.demographics_dates?.solos.join(', ')||'pendiente')+'. '+d.limitations.join(' ');$('territory-status').textContent=`Periodo ${d.period.start} a ${d.period.end_exclusive} (fin exclusivo). ${d.demographics_complete?'Demografía completa.':'Demografía pendiente o incompleta: faltan datos oficiales para calcular todas las tasas y el índice.'} Actividades sin distrito reconocido: ${d.unmapped_events}.`;
const rows=[...d.districts].sort((a,b)=>(metricValue(b)??-1)-(metricValue(a)??-1));const max=Math.max(...rows.map(r=>metricValue(r)||0),1);$('chart').replaceChildren();for(const r of rows){const row=node('div',undefined,'bar-row'),track=node('div',undefined,'bar-track'),bar=node('div',undefined,'bar');bar.style.width=(100*(metricValue(r)||0)/max)+'%';track.append(bar);row.append(node('span',r.distrito),track,node('span',metricValue(r)??'Sin datos'));$('chart').append(row);}renderDistrictMap(d,max);$('export-territory').hidden=false;}
function renderDistrictMap(d,max){const dest=$('district-map');dest.replaceChildren(node('h3',$('metric').selectedOptions[0].textContent));if(!d.geojson){dest.append(node('p','Contornos oficiales pendientes de descargar. La tabla y el gráfico siguen disponibles.','warning'));return;}const polygons=[];for(const f of d.geojson.features){const gs=f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.type==='MultiPolygon'?f.geometry.coordinates:[];for(const poly of gs)polygons.push({f,poly});}const all=polygons.flatMap(p=>p.poly.flat());if(!all.length)return;const proj=project(all),svg=svgEl('svg',{viewBox:'0 0 900 540',role:'img','aria-label':'Mapa de los 21 distritos según el indicador seleccionado'});for(const{f,poly}of polygons){const r=d.districts.find(r=>r.codigo_distrito===String(f.properties.codigo_distrito).padStart(2,'0'));const v=r?metricValue(r):null;const path=svgEl('path',{d:poly.map(ring=>ring.map((pt,i)=>`${i?'L':'M'}${proj(pt).join(' ')}`).join(' ')+'Z').join(' '),fill:v==null?'#c5cdd1':`hsl(157 45% ${88-55*v/max}%)`,'fill-rule':'evenodd',tabindex:'0'});path.append(nodeSvgTitle(`${r?.distrito||'Distrito'}: ${v??'Sin datos'}`));svg.append(path);}dest.append(svg,node('p','Gris: sin datos. Verde más oscuro: mayor valor. El índice es relativo a los distritos comparados.','muted'));}
$('period').addEventListener('submit',async e=>{e.preventDefault();const b=e.submitter||e.currentTarget.querySelector('button');b.disabled=true;$('territory-status').textContent='Integrando datos…';try{lastTerritory=await api(`/api/territory?inicio=${$('from').value}&fin=${$('until').value}`);renderTerritory();}catch(e){$('territory-status').textContent=e.message;}finally{b.disabled=false;}});$('metric').onchange=()=>{if(lastTerritory)renderTerritory();};$('export-territory').onclick=()=>{const rows=lastTerritory.districts;const keys=Object.keys(rows[0]);const quote=v=>'"'+String(v??'').replaceAll('"','""')+'"';download('distritos-integrados.csv','\uFEFF'+[keys,...rows.map(r=>keys.map(k=>r[k]))].map(r=>r.map(quote).join(',')).join('\r\n'),'text/csv;charset=utf-8');};
api('/api/options').then(o=>{for(const v of o.intereses){const l=node('label'),i=node('input');i.type='checkbox';i.value=v;l.append(i,document.createTextNode(' '+v));$('interests').append(l);}}).catch(()=>{$('interests').textContent='No se pudieron cargar los intereses; se usarán todos.';});updateOptionHints();showPage();

function showPage(){
 const districts=location.hash==='#territorio';
 $('plan').hidden=districts;$('territorio').hidden=!districts;
 document.querySelectorAll('.app-header nav a[href^="#"]').forEach(link=>{if((link.hash==='#territorio')===districts)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');});
 if(districts&&!lastTerritory)$('period').requestSubmit();
 if(!districts&&planMap)requestAnimationFrame(()=>planMap?.invalidateSize({pan:false}));
}
window.addEventListener('hashchange',showPage);
