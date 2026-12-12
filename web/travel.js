'use strict';
(function(root){
 function point(lat,lon){
  if(lat==null||lon==null||String(lat).trim()===''||String(lon).trim()==='')return null;
  const a=Number(lat),b=Number(lon);
  return Number.isFinite(a)&&Number.isFinite(b)&&a>=-90&&a<=90&&b>=-180&&b<=180?`${a},${b}`:null;
 }
 function transitURL(row,origin){
  const destination=point(row.latitud,row.longitud);
  if(!destination)return null;
  const query=new URLSearchParams({api:'1',destination,travelmode:'transit'});
  const start=origin&&point(origin.lat,origin.lon);if(start)query.set('origin',start);
  return 'https://www.google.com/maps/dir/?'+query;
 }
 function panel(row,origin){
  const url=transitURL(row,origin);if(!url)return null;
  const container=document.createElement('div');container.className='transit-directions';
  const link=document.createElement('a');link.href=url;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Ver autobús o metro en Google Maps ↗';container.append(link);
  const help=document.createElement('p');help.className='muted';
  const date=/^\d{4}-\d{2}-\d{2}$/.test(row.fecha||'')?new Date(row.fecha+'T12:00:00'):null;
  if(date&&!Number.isNaN(date.getTime())&&/^\d{2}:\d{2}$/.test(row.hora_inicio||'')){
   help.textContent='Para llegar el '+new Intl.DateTimeFormat('es-ES',{weekday:'long',day:'numeric',month:'long',year:'numeric'}).format(date)+' a las '+row.hora_inicio+'. En Google Maps, elige «Llegar a» y pon esa fecha y hora.';
  }else help.textContent='Consulta allí los horarios y la accesibilidad del viaje.';
  container.append(help);return container;
 }
 const api={transitURL,panel};
 if(typeof module==='object'&&module.exports)module.exports=api;
 else root.VTMTravel=api;
})(typeof window==='undefined'?globalThis:window);
