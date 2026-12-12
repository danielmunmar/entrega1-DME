(() => {
  const status=document.querySelector('#detail-status'), article=document.querySelector('#place-detail');
  const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  const link=(parent,url,text)=>{try{const u=new URL(url);if(!['https:','http:'].includes(u.protocol))return;const a=el('a',text);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';parent.append(a);}catch{}};
  async function load(){
    const params=new URLSearchParams(location.search),id=params.get('id');
    if(!id){status.textContent='Falta el identificador del lugar. Vuelve al listado y abre una ficha.';return;}
    const query=params.get('municipio');
    const [response,info]=await Promise.all([fetch('/api/places'+(query?'?municipio='+encodeURIComponent(query):'')),CentreUI.ready]);
    if(!response.ok)throw Error('No se pudo cargar la ficha.');
    const data=await response.json(),p=data.places.find(p=>p.id===id);
    if(!p){status.textContent='No encontramos este lugar en el catálogo actual. Vuelve al listado para consultar los disponibles.';return;}
    const enriched=info[p.id];document.title=p.nombre+' — ViveTuMunicipio';
    const hero=el('header',undefined,'place-detail-hero');hero.append(el('p',p.tipo,'eyebrow'),el('h1',enriched?.nombre||p.nombre),el('p',[p.direccion,p.distrito,p.municipio].filter(Boolean).join(' · ')));
    const actions=el('div',undefined,'detail-actions');link(actions,p.url_fuente,'Consultar ficha oficial ↗');
    const addressQuery=[p.direccion,p.municipio].filter(Boolean).join(', ');
    if(addressQuery)link(actions,'https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(addressQuery+', Comunidad de Madrid, España'),'Ver ubicación en Google Maps ↗');
    hero.append(actions);article.append(hero);
    const note=el('p','Es un lugar permanente, no una actividad con fecha. Confirma servicios, condiciones y horarios con el centro antes de ir.','detail-notice');article.append(note);
    if(enriched?.tags?.length){const section=el('section',undefined,'detail-section');section.append(el('h2','El centro de un vistazo'));CentreUI.tags(section,enriched.tags,Infinity);section.append(el('p','Etiquetas orientativas extraídas de la descripción publicada. No garantizan disponibilidad actual.','centre-tags-note'));const evidence=el('details',undefined,'tag-evidence');evidence.append(el('summary','De dónde sale cada etiqueta'));const list=el('dl');enriched.tags.forEach(t=>{list.append(el('dt',t.label),el('dd',t.evidence));});evidence.append(list);section.append(evidence);article.append(section);}
    const practical=el('section',undefined,'detail-section');practical.append(el('h2','Para preparar tu visita'));const facts=el('dl',undefined,'detail-facts');
    for(const [key,label] of [['horario','Horario publicado'],['telefono','Teléfono'],['email','Correo electrónico'],['direccion','Dirección'],['distrito','Distrito'],['barrio','Barrio'],['municipio','Municipio'],['accesibilidad','Accesibilidad indicada por la fuente'],['estado','Estado publicado'],['elementos','Número de elementos publicado']]){
      const box=el('div');box.append(el('dt',label),el('dd',p[key]||'Sin publicar'));facts.append(box);
    }
    practical.append(facts);article.append(practical);
    const description=el('section',undefined,'detail-section');description.append(el('h2','Equipamiento, servicios y actividades'),el('p',enriched?.descripcion||p.equipamiento||'La fuente no publica una descripción de los servicios.','detail-description'));
    if(enriched && enriched.descripcion!==p.equipamiento){const original=el('details',undefined,'tag-evidence');original.append(el('summary','Ver texto original de la fuente'),el('p',p.equipamiento,'detail-description'));description.append(original);}
    article.append(description);
    if(p.equipamiento_en_direccion?.length){const section=el('section',undefined,'detail-section');section.append(el('h2','Equipamiento publicado en esta dirección'),el('p','Coincide el punto de dirección de la fuente. Puede haber varias áreas; no se garantiza que cada elemento pertenezca a este lugar.'));const list=el('ul');p.equipamiento_en_direccion.forEach(e=>{const li=el('li',[e.nombre,e.equipamiento||'Modelo sin publicar',e.estado].filter(Boolean).join(' · '));link(li,e.url_fuente,' Fuente oficial ↗');list.append(li);});section.append(list);article.append(section);}
    const source=el('section',undefined,'detail-section');source.append(el('h2','Datos y procedencia'));const dl=el('dl',undefined,'detail-facts');for(const [key,label] of [['id','Identificador'],['anio','Año de la fuente'],['latitud','Latitud'],['longitud','Longitud'],['ndp','Punto de dirección'],['codigo_interno','Código interno']]){if(!p[key])continue;const box=el('div');box.append(el('dt',label),el('dd',p[key]));dl.append(box);}source.append(dl);link(source,p.dataset_fuente,'Consultar conjunto de datos oficial ↗');source.append(el('p','La información procede del catálogo incorporado a ViveTuMunicipio. No se ha comprobado en tiempo real con el centro.','centre-tags-note'));article.append(source);
    status.textContent='';article.hidden=false;
  }
  load().catch(()=>{status.textContent='No se pudo cargar la ficha. Comprueba la conexión con la aplicación y vuelve a intentarlo.';const retry=el('button','Volver a intentar','secondary');retry.addEventListener('click',()=>location.reload());status.append(retry);});
})();
