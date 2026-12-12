/* Local-only saved plans and self-contained image cards. No remote image dependencies. */
(() => {
  const KEY = 'vtm.plans.v1';
  const fields = ['id','nombre','fecha','hora_inicio','hora_fin','centro','direccion','municipio','telefono','horario','tipo','precio','gratuito','url_fuente','publico_objetivo'];
  let saved = [];
  let timer;
  function decodeLabel(value) {
    // Only parse isolated character references, never source markup.
    const decoder = document.createElement('textarea');
    for (let i = 0; i < 5; i++) {
      const decoded = value.replace(/&(?:#[0-9]+|#[xX][0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]+);/g, entity => {
        decoder.innerHTML = entity;
        return decoder.value;
      });
      if (decoded === value) break;
      value = decoded;
    }
    return value.normalize('NFC');
  }
  function clean(item, kind) {
    if (!item || typeof item !== 'object' || !['event','place'].includes(kind) || typeof item.nombre !== 'string' || !item.nombre.trim()) return null;
    const result = {kind};
    fields.forEach(k => { result[k] = typeof item[k] === 'string' ? item[k].slice(0,3000) : ''; });
    ['nombre','direccion','centro','municipio'].forEach(k => { result[k] = decodeLabel(result[k]); });
    if (kind === 'event' && (!/^\d{4}-\d{2}-\d{2}$/.test(result.fecha) || Number.isNaN(Date.parse(result.fecha)) || new Date(result.fecha).toISOString().slice(0,10) !== result.fecha)) return null;
    return result;
  }
  function key(item) { return JSON.stringify([item.kind,item.id || item.nombre,item.municipio,item.fecha,item.hora_inicio,item.direccion]); }
  function read() {
    try {
      const value = JSON.parse(localStorage.getItem(KEY) || '[]');
      const unique = new Map();
      if (Array.isArray(value)) value.slice(0,200).forEach(item => { const safe = clean(item,item?.kind); if (safe) unique.set(key(safe),safe); });
      return [...unique.values()];
    } catch { return []; }
  }
  function node(tag,text,cls) { const n = document.createElement(tag); if(text !== undefined) n.textContent=text; if(cls) n.className=cls; return n; }
  function icon(name) {
    const paths={heart:'M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z',calendar:'M4 5h16v16H4ZM8 2v6M16 2v6M4 11h16',pin:'M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0ZM10 10h4',download:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5'};
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    for(const [k,v] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':'1.8','stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':'true'})) svg.setAttribute(k,v);
    const path=document.createElementNS(svg.namespaceURI,'path'); path.setAttribute('d',paths[name]);svg.append(path); return svg;
  }
  function tell(text) { const box=document.querySelector('#plan-feedback'); box.textContent=text;box.hidden=false;clearTimeout(timer);timer=setTimeout(()=>{box.hidden=true;},7000); }
  function persist(next) {
    try { localStorage.setItem(KEY,JSON.stringify(next)); saved=next; return true; }
    catch { tell('No se pudo guardar en este navegador. Puedes descargar la imagen para conservar el plan.'); return false; }
  }
  function sync() {
    document.querySelector('#plans-count').textContent=saved.length;
    document.querySelectorAll('[data-plan-key]').forEach(b=>{
      const yes=saved.some(i=>key(i)===b.dataset.planKey);
      b.setAttribute('aria-pressed',String(yes)); b.replaceChildren(icon('heart'),node('span',yes?'Guardado en Mis planes':'Guardar en Mis planes'));
    });
  }
  function button(item,kind) {
    const data=clean(item,kind), b=node('button',undefined,'save-plan');b.type='button';
    if(!data){b.disabled=true;b.textContent='No se puede guardar';return b;}
    b.dataset.planKey=key(data);
    const yes=saved.some(i=>key(i)===key(data));b.setAttribute('aria-pressed',String(yes));
    b.append(icon('heart'),node('span',yes?'Guardado en Mis planes':'Guardar en Mis planes'));
    b.addEventListener('click',()=>{
      const exists=saved.some(i=>key(i)===key(data));
      if(!exists && saved.length>=200){tell('Has guardado 200 planes. Quita alguno para añadir otro.');return;}
      if(persist(exists?saved.filter(i=>key(i)!==key(data)):[...saved,data])) {sync();render();tell(exists?'Plan quitado de Mis planes.':'Plan guardado. En Mis planes puedes descargar su imagen.');}
      else preview(data);
    });return b;
  }
  function today() {return new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Madrid',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());}
  function past(item) {return item.kind==='event' && item.fecha<today();}
  function dateText(item) {return item.kind==='place'?'Lugar para visitar · Sin fecha reservada':new Intl.DateTimeFormat('es-ES',{day:'numeric',month:'long',year:'numeric'}).format(new Date(item.fecha+'T12:00:00'));}
  function timeText(item) {return item.kind==='place'?(item.horario || 'Horario sin publicar'): (item.hora_inicio || 'Hora sin publicar')+(item.hora_fin?' – '+item.hora_fin:' · fin sin publicar');}
  function sourceLink(parent,item) {
    try {const url=new URL(item.url_fuente);if(!['https:','http:'].includes(url.protocol))return;
      const a=node('a','Consultar fuente oficial ↗');a.href=url.href;a.target='_blank';a.rel='noopener noreferrer';parent.append(a);
    }catch{}
  }
  function render() {
    sync();const list=document.querySelector('#saved-plans-list');list.replaceChildren();
    if(!saved.length){const empty=node('div',undefined,'plans-empty');empty.append(icon('heart'),node('h3','Aquí empiezan tus próximos planes'),node('p','Pulsa el corazón de una actividad o de un lugar. Lo tendrás aquí para consultarlo y llevarte una imagen.'));const explore=node('button','Explorar actividades','primary');explore.type='button';explore.addEventListener('click',()=>{setView('activities');document.querySelector('#explore').scrollIntoView({block:'start'});});empty.append(explore);list.append(empty);return;}
    const groups=[['Para disfrutar',saved.filter(i=>i.kind==='event'&&!past(i))],['Lugares que quiero conocer',saved.filter(i=>i.kind==='place')],['Recuerdos · actividades pasadas',saved.filter(past)]];
    for(const [title,items] of groups){if(!items.length)continue;const section=node('section',undefined,'saved-group');section.append(node('h3',title+' · '+items.length));const grid=node('div',undefined,'saved-grid');
      items.sort((a,b)=>(a.fecha||'').localeCompare(b.fecha||''));
      items.forEach(item=>{const card=node('article',undefined,'saved-card'+(past(item)?' saved-past':''));const stamp=node('div',undefined,'saved-stamp');stamp.append(icon(item.kind==='place'?'pin':'calendar'),node('span',past(item)?'ACTIVIDAD PASADA':item.kind==='place'?'A TU RITMO':'EN TU AGENDA'));card.append(stamp,node('h4',item.nombre),node('p',dateText(item),'saved-date'));
        if(item.kind==='event'){const labels={mayores:'Público: Mayores',general:'Público: General',no_especificado:'Público: No especificado'};const audience=Object.hasOwn(labels,item.publico_objetivo)?item.publico_objetivo:'no_especificado';const badge=node('p',labels[audience],'audience-badge audience-'+audience);badge.dataset.audience=audience;card.append(badge);}
        const facts=node('div',undefined,'saved-facts');facts.append(node('p',timeText(item)),node('p',[item.centro,item.direccion,item.municipio].filter(Boolean).join(' · ') || 'Dirección sin publicar'));card.append(facts);
        const image=node('button',undefined,'primary image-action');image.type='button';image.append(icon('download'),node('span','Guardar imagen'));image.addEventListener('click',()=>preview(item));card.append(image);
        const actions=node('div',undefined,'saved-actions');sourceLink(actions,item);const remove=node('button','Quitar','text-button');remove.type='button';remove.setAttribute('aria-label','Quitar '+item.nombre+' de Mis planes');remove.addEventListener('click',()=>{if(persist(saved.filter(i=>key(i)!==key(item)))){render();document.querySelector('#plans-title').setAttribute('tabindex','-1');document.querySelector('#plans-title').focus();tell('Plan quitado. Puedes volver a guardarlo desde su ficha.');}});actions.append(remove);card.append(actions);grid.append(card);});section.append(grid);list.append(section);
    }
  }
  // Lay out wrapped text before drawing: long venue names and schedules expand the card.
  function imageCanvas(item) {
    const canvas=document.createElement('canvas');canvas.width=1080;
    const ctx=canvas.getContext('2d');if(!ctx)throw new Error('Canvas unavailable');
    const ink='#153f34',green='#164e42',muted='#526854';
    const font=(size,bold=false)=>{ctx.font=`${bold?'700':'400'} ${size}px Arial`;};
    const wrap=(text,size,width,bold=false)=>{
      font(size,bold);const lines=[];let line='';
      for(const word of String(text).split(/\s+/)){
        if(ctx.measureText((line?line+' ':'')+word).width<=width){line+=(line?' ':'')+word;continue;}
        if(line){lines.push(line);line='';}
        for(const ch of word){if(ctx.measureText(line+ch).width>width){lines.push(line);line='';}line+=ch;}
      }
      if(line)lines.push(line);return lines;
    };
    const title=wrap(item.nombre,48,880,true);
    const dated=item.kind==='event',historical=past(item);
    const venue=wrap(item.centro || (dated?'Lugar de la actividad':'Dirección del lugar'),34,740,true);
    const street=wrap(item.direccion || 'Dirección sin publicar',34,740);
    const town=wrap(item.municipio || 'Municipio sin publicar',29,740);
    const schedule=dated?[]:wrap(item.horario || 'Consulta el horario antes de ir',32,740);
    const phone=item.telefono?wrap(item.telefono,34,740,true):[];
    const price=dated?wrap(item.gratuito==='si'?'Gratuita según la fuente':item.precio||'Precio sin confirmar',28,880):[];
    const notice=wrap(historical?'Actividad pasada. Conserva esta tarjeta como recuerdo; no es una convocatoria actual.':dated?'Guardar este plan no reserva una plaza. Confirma horario e inscripción antes de ir.':'Confirma el horario y los servicios con el centro antes de ir.',26,840);
    const titleY=255,timeY=titleY+title.length*60+10;
    const timeHeight=dated?260:Math.max(180,100+schedule.length*43);
    const locationY=timeY+timeHeight+24;
    const locationHeight=145+venue.length*44+street.length*44+town.length*39;
    const phoneY=locationY+locationHeight+24;
    const phoneHeight=phone.length?105+phone.length*43:0;
    const priceY=phoneY+phoneHeight+(phone.length?24:0);
    const noteY=priceY+price.length*39+(price.length?24:0);
    const noteHeight=notice.length*36+48;
    canvas.height=Math.ceil(noteY+noteHeight+130);
    const box=(x,y,w,h,color,r=24)=>{ctx.fillStyle=color;ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fill();};
    const text=(lines,x,y,size,color=ink,bold=false,leading=size*1.3)=>{font(size,bold);ctx.fillStyle=color;lines.forEach((line,i)=>ctx.fillText(line,x,y+i*leading));};
    const symbol=(kind,x,y)=>{
      ctx.save();ctx.translate(x,y);ctx.scale(2,2);ctx.strokeStyle=green;ctx.lineWidth=2;ctx.lineCap='round';ctx.lineJoin='round';
      const paths={pin:'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0',clock:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 6v6l4 3',phone:'M5 2 2 5c0 9 8 17 17 17l3-3-5-5-3 3c-3-1-6-4-7-7l3-3Z'};
      ctx.stroke(new Path2D(paths[kind]));ctx.restore();
    };
    box(0,0,1080,canvas.height,'#f6f5ec',0);
    box(0,0,1080,180,green,0);box(60,49,76,76,'#e1eb9c',24);
    text(['♡'],77,104,48,green);text(['ViveTuMunicipio'],160,89,36,'#fff',true);
    text(['MIS PLANES · PARA LLEVAR CONTIGO'],160,130,23,'#e1eb9c');
    text(title,80,titleY,48,ink,true,60);
    if(dated){
      const date=new Date(item.fecha+'T12:00:00');
      box(80,timeY,920,timeHeight,'#fff');box(80,timeY,250,timeHeight,historical?'#f4e6ce':'#e4edc8');
      ctx.textAlign='center';
      text([new Intl.DateTimeFormat('es-ES',{weekday:'long'}).format(date).toLocaleUpperCase('es')],205,timeY+47,24,ink,true);
      text([String(date.getDate())],205,timeY+147,88,ink,true);
      text([new Intl.DateTimeFormat('es-ES',{month:'long'}).format(date)],205,timeY+194,32,ink,true);
      text([String(date.getFullYear())],205,timeY+232,25,muted);ctx.textAlign='left';
      symbol('clock',372,timeY+38);
      text([historical?'ACTIVIDAD PASADA':'TU PRÓXIMO PLAN'],440,timeY+72,24,historical?'#78531c':green,true);
      text([item.hora_inicio || 'Hora sin publicar'],372,timeY+145,54,ink,true);
      text([item.hora_fin?'Hasta las '+item.hora_fin:'Hora de fin sin publicar'],372,timeY+198,29,muted);
    }else{
      box(80,timeY,920,timeHeight,'#e4edc8');symbol('clock',112,timeY+32);
      text(['A TU RITMO · HORARIO'],185,timeY+65,24,green,true);
      text(schedule,185,timeY+115,32,ink,false,43);
    }
    box(80,locationY,920,locationHeight,'#fff');symbol('pin',112,locationY+32);
    text(['DÓNDE NOS VEMOS'],185,locationY+65,24,green,true);
    let ly=locationY+120;text(venue,185,ly,34,ink,true,44);ly+=venue.length*44+14;
    text(street,185,ly,34,ink,false,44);ly+=street.length*44+10;
    text(town,185,ly,29,muted,false,39);
    if(phone.length){box(80,phoneY,920,phoneHeight,'#e7efe9');symbol('phone',112,phoneY+30);text(['TELÉFONO DE CONTACTO'],185,phoneY+62,24,green,true);text(phone,185,phoneY+114,34,ink,true,43);}
    if(price.length)text(price,100,priceY+30,28,muted,false,39);
    box(80,noteY,920,noteHeight,historical?'#f4e6ce':'#edeede',18);text(notice,120,noteY+44,26,'#5b512f',false,36);
    text(['Consulta los detalles en Mis planes · ViveTuMunicipio'],80,canvas.height-66,25,green,true);
    text(['Guardado el '+new Intl.DateTimeFormat('es-ES').format(new Date())+' · La información puede cambiar.'],80,canvas.height-28,22,muted);
    return canvas;
  }
  function preview(item) {
    try{const canvas=imageCanvas(item),dialog=document.querySelector('#plan-image-dialog');const data=canvas.toDataURL('image/png');document.querySelector('#plan-image-preview').src=data;const a=document.querySelector('#download-plan-image');a.href=data;a.download='ViveTuMunicipio-'+item.nombre.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-zA-Z0-9]+/g,'-').slice(0,65)+'.png';if(!dialog.open)dialog.showModal();}
    catch{tell('No se pudo generar la imagen. Tus planes siguen disponibles aquí.');}
  }
  saved=read();window.VTMPlans={button,render};
  document.querySelector('#close-plan-image').addEventListener('click',()=>document.querySelector('#plan-image-dialog').close());
  document.querySelector('#download-plan-image').addEventListener('click',()=>tell('Descarga solicitada. Busca la imagen en las descargas de tu navegador.'));
  window.addEventListener('storage',event=>{if(event.key===KEY || event.key===null){saved=read();render();}});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)render();});
  render();
})();
