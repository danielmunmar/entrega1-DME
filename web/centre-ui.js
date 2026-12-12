/* Shared visual vocabulary for local centre descriptions. */
window.CentreUI = (() => {
  const paths = {
    meal:'M5 3v7m-3-7v5a3 3 0 0 0 6 0V3M5 11v10M18 3v18m0-18c-5 3-5 10 0 10',
    coffee:'M4 5h12v10a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5ZM16 6h2a3 3 0 0 1 0 6h-2',
    book:'M12 5v16M3 3l9 2 9-2v16l-9 2-9-2Z',
    screen:'M3 3h18v14H3ZM8 21h8m-4-4v4',
    art:'m4 16 12-12 4 4L8 20H4ZM14 6l4 4',
    move:'M3 12h18M6 7v10M18 7v10M3 9v6M21 9v6',
    wifi:'M2 8a16 16 0 0 1 20 0M5 12a11 11 0 0 1 14 0M8 16a6 6 0 0 1 8 0M12 20h.01',
    scissors:'M8 8 20 20M8 16 20 4M3 4h4v5H3ZM3 15h4v5H3Z',
    care:'M9 3h6v6h6v6h-6v6H9v-6H3V9h6Z',
    music:'M9 18V5l11-2v13M9 18a3 3 0 1 1-3-3h3m11 1a3 3 0 1 1-3-3h3',
    pin:'M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0ZM12 9v2',
    games:'M4 4h16v16H4ZM8 8h.01M16 16h.01M12 12h.01',
    people:'M8 3a3 3 0 1 1 0 6 3 3 0 0 1 0-6ZM2 21v-5a6 6 0 0 1 12 0v5m2-17a3 3 0 0 1 0 6m1 3a5 5 0 0 1 5 5v3'
  };
  function icon(name){const s=document.createElementNS('http://www.w3.org/2000/svg','svg');for(const [k,v] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':'1.6','stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':'true'}))s.setAttribute(k,v);const p=document.createElementNS(s.namespaceURI,'path');p.setAttribute('d',paths[name]||paths.book);s.append(p);return s;}
  const ready=fetch('centre-tags.json').then(r=>{if(!r.ok)throw Error('tags');return r.json();}).then(d=>d.centres || {}).catch(()=>({}));
  const tones = {meal:'food',coffee:'food',book:'culture',music:'culture',screen:'digital',wifi:'digital',art:'creative',scissors:'care',care:'care',move:'active',pin:'active',games:'social',people:'social'};
  function tags(container,items,limit=6){const list=document.createElement('ul');list.className='centre-tags';list.setAttribute('aria-label','Servicios y actividades descritos en la fuente');items.slice(0,limit).forEach(t=>{const li=document.createElement('li');li.className='tag-'+(tones[t.icon] || 'culture');li.append(icon(t.icon),document.createTextNode(t.label));list.append(li);});container.append(list);}
  function detailLink(place){const a=document.createElement('a');a.href='lugar.html?id='+encodeURIComponent(place.id)+'&municipio='+encodeURIComponent(place.municipio);a.target='_blank';a.rel='noopener noreferrer';a.className='place-detail-link';a.textContent='Conocer este lugar ↗';a.setAttribute('aria-label','Conocer '+place.nombre+' (nueva pestaña)');return a;}
  return {ready,tags,detailLink,icon,tone:name=>'tag-'+(tones[name] || 'culture')};
})();
