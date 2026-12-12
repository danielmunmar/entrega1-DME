const assert=require('node:assert/strict');
const {transitURL}=require('../web/travel.js');
const url=new URL(transitURL({latitud:'40.42',longitud:'-3.7'},{lat:40.41,lon:-3.69}));
assert.equal(url.hostname,'www.google.com');
assert.equal(url.searchParams.get('travelmode'),'transit');
assert.equal(url.searchParams.get('origin'),'40.41,-3.69');
assert.equal(url.searchParams.get('destination'),'40.42,-3.7');
assert.equal(url.searchParams.get('arrival_time'),null); // Maps URLs do not support scheduling.
assert.equal(transitURL({latitud:'',longitud:'-3.7'}),null);
assert.equal(transitURL({latitud:Infinity,longitud:0}),null);
assert.equal(new URL(transitURL({latitud:40.42,longitud:-3.7})).searchParams.has('origin'),false);
console.log('Enlace de transporte: origen, destino, modo y coordenadas comprobados.');
