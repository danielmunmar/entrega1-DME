const form = document.querySelector('#planner-form');
const municipio = document.querySelector('#municipio');
const intereses = document.querySelector('#intereses');
const cards = document.querySelector('#cards');
const status = document.querySelector('#status');
const submit = form.querySelector('[type=submit]');
const labels = {movimiento:'Moverme', naturaleza:'Naturaleza', cultura:'Cultura', conversacion:'Conversar', tecnologia:'Tecnología', aprendizaje:'Aprender', bienestar:'Bienestar'};
let datedMunicipalities = new Set();
let municipalityRequest = 0;
let searchRequest = 0;
let places = [];
let placeLimit = 6;
let selectedPlaceTags = new Set();
let placeTagCatalog = [];
let pastEvents = [];
let pastLimit = 3;
const categoryIcons = {movimiento:'↗', naturaleza:'♧', cultura:'♫', conversacion:'☷', tecnologia:'⌘', aprendizaje:'✦', bienestar:'♡'};
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function checkbox(container, value, text) {
  const label = element('label');
  const input = element('input');
  input.type = 'checkbox'; input.value = value;
  label.append(input, document.createTextNode(' ' + text)); container.append(label);
}
function dateParts(rawDate) {
  const [year, month, day] = rawDate.split('-').map(Number);
  const date = new Date(year, month - 1, day);
  return {day: String(day), month: new Intl.DateTimeFormat('es-ES', {month:'short'}).format(date).replace('.', ''), weekday: new Intl.DateTimeFormat('es-ES', {weekday:'short'}).format(date).replace('.', '')};
}
async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'No se pudo completar la petición.');
  return data;
}
async function init() {
  submit.disabled = true;
  const data = await request('/api/options');
  municipio.replaceChildren(element('option', 'Selecciona un municipio'));
  municipio.firstChild.value = '';
  datedMunicipalities = new Set(data.municipios_con_eventos);
  [['Actividades con fecha y hora', data.municipios_con_eventos], ['Información anual de talleres', data.municipios_solo_anuales]].forEach(([label, names]) => {
    if (!names.length) return;
    const group = element('optgroup'); group.label = label;
    names.forEach(name => group.append(element('option', name))); municipio.append(group);
  });
  data.intereses.forEach(value => checkbox(intereses, value, labels[value] || value));
  document.querySelector('#coverage').textContent = `Hay actividades con fecha y hora para: ${data.municipios_con_eventos.join(', ') || 'ningún municipio'}. Los demás municipios tienen información anual de talleres: elige uno para consultarla directamente.`;
  const week = document.querySelector('#week'); week.value = data.today; week.min = data.today;
  ['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'].forEach((name, i) => checkbox(document.querySelector('#days'), i, name));
  restorePreferences(data);
  submit.disabled = false;
  catalogReady = true;
  await changeMunicipality();
  preferencesReady = true;
  setView(location.hash === '#my-plans' ? 'plans' : location.hash === '#places-section' ? 'places' : location.hash === '#planner' ? 'activities' : savedPreferences.view || 'activities', false);
}
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (!datedMunicipalities.has(municipio.value)) return;
  const token = ++searchRequest;
  const selectedMunicipality = municipio.value;
  const chosen = [...intereses.querySelectorAll(':checked')].map(x => x.value);
  if (!chosen.length) { status.textContent = 'Selecciona al menos un interés.'; intereses.querySelector('input')?.focus(); return; }
  const days = [...document.querySelectorAll('#days :checked')].map(x => Number(x.value));
  const payload = {solo_sin_escalones:document.querySelector('#step-free').checked, publico:document.querySelector('#audience').value, municipio: municipio.value, intereses: chosen, momento: document.querySelector('#moment').value, solo_gratuitas: document.querySelector('#free-only').checked, solo_accesibles: document.querySelector('#accessible').checked, limite: 3, semana_inicio: document.querySelector('#week').value};
  if (days.length) payload.dias = days;
  savePreferences();
  document.querySelector('#retry-search').hidden = true;
  form.classList.add('is-loading');
  submit.textContent = 'Buscando…';
  submit.disabled = true; status.textContent = 'Buscando actividades…';
  cards.replaceChildren(); document.querySelector('#results').hidden = true;
  try {
    const data = await request('/api/recommendations', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    if (token !== searchRequest || selectedMunicipality !== municipio.value) return;
    render(data.recommendations);
    render(data.additional_matches, document.querySelector('#additional-cards'), true);
    document.querySelector('#additional-section').hidden = !data.additional_matches.length;
    document.querySelector('#weekly-heading').hidden = false;
    document.querySelector('#results').hidden = false;
    const start = dateParts(data.semana_inicio);
    const endDate = new Date(Number(data.semana_inicio.slice(0,4)), Number(data.semana_inicio.slice(5,7))-1, Number(data.semana_inicio.slice(8,10)) + 6);
    const end = new Intl.DateTimeFormat('es-ES', {day:'numeric', month:'long'}).format(endDate);
    document.querySelector('#week-label').textContent = `${start.day} ${start.month} – ${end}`;
    renderFilters(chosen, days, payload.momento, document.querySelector('#week').value);
    status.textContent = `${data.count} actividades encontradas.`;
    if (activeView === 'activities') document.querySelector('#results').scrollIntoView?.({block:'start'});
  } catch (error) { if (token === searchRequest) { status.textContent = error.message; document.querySelector('#retry-search').hidden = false; } }
  finally { if (token === searchRequest) { submit.disabled = false; submit.textContent = 'Buscar actividades'; form.classList.remove('is-loading'); } }
});
function renderFilters(chosen, days, moment, week) {
  const container = document.querySelector('#active-filters'); container.replaceChildren();
  const values = [municipio.value, ({todos:'Público: Todas las actividades',mayores:'Público: Mayores',general:'Público: General'}[document.querySelector('#audience').value]), ...chosen.map(value => labels[value] || value), moment === 'manana' ? 'Por la mañana' : moment === 'tarde' ? 'Por la tarde' : 'Cualquier momento', displayDate(week)];
  if (days.length) values.push(`${days.length} ${days.length === 1 ? 'día disponible' : 'días disponibles'}`);
  if (document.querySelector('#accessible').checked) values.push('Accesibilidad indicada');
  if (document.querySelector('#free-only').checked) values.push('Solo gratuitas');
  values.forEach(value => container.append(element('span', value)));
}
function render(items, container = cards, additional = false, historical = false) {
  container.replaceChildren();
  if (!items.length) {
    container.append(element('p', additional ? 'No hay más actividades que cumplan tus filtros en esos siete días. Ya puedes consultar las propuestas del plan.' : 'No hay actividades oficiales que cumplan estos filtros en esos siete días. Prueba otra fecha o disponibilidad.', 'empty-state'));
    if (!additional) addSearchSuggestions(container);
    return;
  }
  items.forEach(item => {
    const card = element('article', undefined, 'card');
    if (Object.hasOwn(categoryIcons, item.categoria)) card.classList.add('category-' + item.categoria);
    if (historical) card.classList.add('past-card');
    const parts = dateParts(item.fecha);
    const dateBox = element('div', undefined, 'card-date');
    const icon = element('span', categoryIcons[item.categoria] || '•', 'card-category');
    icon.setAttribute('aria-hidden', 'true');
    dateBox.append(element('span', parts.weekday, 'day-name'), element('span', parts.day, 'day-number'), element('span', parts.month, 'month-name'), icon);
    const main = element('div', undefined, 'card-main');
    const topline = element('div', undefined, 'card-topline');
    const affinity = affinityGrade(item.score);
    const affinityBadge = element('span', undefined, 'affinity-badge affinity-' + affinity.grade.toLowerCase());
    affinityBadge.append(element('strong', affinity.grade), element('span', 'Afinidad ' + affinity.label));
    topline.append(element('span', labels[item.categoria] || item.categoria, 'category-label'));
    topline.append(historical ? element('span', 'Actividad pasada · ' + displayDate(item.fecha), 'past-badge') : affinityBadge);
    const audienceLabels = {
      mayores: 'Público: Mayores',
      general: 'Público: General',
      adultos_y_jovenes: 'Público: Adultos y jóvenes',
      infantil: 'Público: Infantil',
      no_especificado: 'Público: No especificado'
    };
    const audience=Object.hasOwn(audienceLabels,item.publico_objetivo)?item.publico_objetivo:'no_especificado';
    const audienceBadge=element('p',audienceLabels[audience],'audience-badge audience-'+audience);audienceBadge.dataset.audience=audience;
    main.append(topline, element('h3', item.nombre), audienceBadge, element('p', item.descripcion, 'card-description'));
    const facts = element('div', undefined, 'card-facts');
    facts.append(element('p', item.hora_inicio + (item.hora_fin ? ' – ' + item.hora_fin : ' · fin sin publicar'), 'card-time'));
    facts.append(element('p', item.centro + ' · ' + (item.direccion || 'Dirección sin publicar') + ' · ' + item.municipio, 'card-location'));
    main.append(facts);
    const badges = element('div', undefined, 'card-badges');
    badges.append(element('span', 'Accesibilidad: ' + (item.accesibilidad_estado === 'indicada' ? 'indicada en la fuente' : 'sin confirmar') + '.', 'info-badge'));
    badges.append(element('span', 'Precio: ' + (item.gratuito === 'si' ? 'gratuita según la fuente' : item.precio || 'gratuidad no confirmada') + '.', 'info-badge'));
    badges.append(element('span',item.step_free_access?.confirmed?'Entrada sin escalones indicada expresamente':'Entrada sin escalones sin confirmar','info-badge'));
    main.append(badges);const transit=window.VTMTravel?.panel(item);if(transit)main.append(transit);
    const notices = element('div', undefined, 'card-notices');
    if (item.publico_objetivo === 'no_especificado') notices.append(element('p', 'No se indica para qué edades es. Pregunta al centro si puedes participar.', 'warning'));
    if (item.publico_objetivo === 'mayores') notices.append(element('p', 'Pensada para personas mayores, según la información de la actividad o del centro. Confirma si necesitas apuntarte antes.'));
    if (item.publico_objetivo === 'general') notices.append(element('p', 'Para personas de distintas edades, también mayores. Confirma si necesitas apuntarte antes.'));
    if (!historical && !additional && !item.hora_fin) notices.append(element('p', 'Con fin desconocido proponemos una sola actividad ese día.', 'warning'));
    if (!historical && item.requiere_confirmacion_bool) notices.append(element('p', 'Confirma fecha, horario e inscripción en la ficha oficial.', 'warning'));
    if (notices.childElementCount) main.append(notices);
    const details = element('details', undefined, 'card-details');
    details.append(element('summary', historical ? 'Información del archivo y fuentes' : 'Por qué aparece este plan y sus fuentes'));
    if (!historical) {
    details.append(element('p', interestExplanation(item), 'interest-match'));
    details.append(element('p', affinity.points === null ? 'Afinidad sin calcular: no hay una puntuación válida.' : 'Afinidad ' + affinity.grade + ': ' + affinity.points + ' puntos de 100. Orientación basada en tus preferencias y los datos disponibles.', 'affinity-explanation'));
    details.append(element('p', '¿Por qué? ' + (item.reasons || []).join('; ') + '.', 'why'));
    }
    if (historical) details.append(element('p', 'La fecha publicada ya ha pasado. Este registro se conserva como referencia y no indica disponibilidad actual.'));
    details.append(element('p', 'Categoría e intereses orientativos, asignados por ViveTuMunicipio.', 'classification-note'));
    const origins = element('div', undefined, 'card-origins');
    (item.provenance || []).forEach(origin => appendLink(origins, origin.dataset,
      origin.dataset.includes('206974') ? 'Fuente: agenda cultural' : 'Fuente: agenda general'));
    details.append(origins);
    main.append(details);
    const actions = element('div', undefined, 'card-actions');
    appendLink(actions, item.url_fuente, historical ? 'Ver ficha del evento pasado ↗' : 'Consultar detalles e inscripción ↗');
    if (!historical) details.append(element('p', 'Confirma cómo participar en la web de la entidad organizadora.', 'action-help'));
    if (item.fecha_actualizacion) details.append(element('p', 'Fecha del registro en el catálogo: ' + displayDate(item.fecha_actualizacion) + '. No confirma cambios posteriores.', 'catalog-date'));
    if (actions.firstElementChild) actions.firstElementChild.classList.add('official-action');
    actions.append(VTMPlans.button(item, 'event'));
    appendMapPreview(main, item);
    card.append(dateBox, main, actions);
    container.append(card);
  });
}
async function renderAnnualOffer(municipality, token) {
  const section = document.querySelector('#annual-offer');
  const list = document.querySelector('#annual-list');
  list.replaceChildren();
  try {
    const data = await request('/api/workshops?municipio=' + encodeURIComponent(municipality));
    if (token !== municipalityRequest) return;
    if (!data.count) { section.hidden = true; return; }
    document.querySelector('#annual-note').textContent = `${data.note} Último año publicado: ${data.latest_year ?? 'sin indicar'}. Confirma con el ayuntamiento si siguen disponibles.`;
    const historical = Number(data.latest_year) < Number(catalogToday.slice(0,4));
    const annualBadge = document.querySelector('#annual-age') || element('p', undefined, 'historical-badge');
    annualBadge.id = 'annual-age';
    annualBadge.textContent = (historical ? 'Oferta histórica · ' : 'Oferta anual · ') + (data.latest_year ?? 'Año sin indicar') + ' · Disponibilidad actual sin confirmar';
    list.before(annualBadge);
    data.workshops.forEach(workshop => {
      const item = element('li', `${workshop.taller} · ${workshop.anio} · ${workshop.talleres_asignados} taller(es) asignado(s)`);
      appendLink(item, workshop.url_fuente, ' Ver fuente oficial');
      appendMapPreview(item, {...workshop, nombre:workshop.taller, mapScope:'municipality'});
      list.append(item);
    });
    section.hidden = false;
  } catch { if (token === municipalityRequest) { section.hidden = false; list.append(element('li', 'No se pudo cargar la oferta anual. Vuelve a elegir el municipio para intentarlo de nuevo.')); } }
}
init().catch(error => { status.textContent = 'No se pudo cargar el catálogo: ' + error.message; document.querySelector('#retry-search').hidden = false; });


function mapsUrl(latitude, longitude) {
  const number = value => {
    const text = String(value ?? '').trim();
    return /^[-+]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(text) ? Number(text) : NaN;
  };
  const lat = number(latitude), lon = number(longitude);
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return null;
  return 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(`${lat},${lon}`);
}
function appendLink(container, raw, text) {
  try {
    const url = new URL(raw);
    if (!['https:', 'http:'].includes(url.protocol)) return;
    const link = element('a', text); link.href = url.href; link.target = '_blank'; link.rel = 'noopener noreferrer'; container.append(link);
  } catch { /* Missing official field: no invented link. */ }
}
function appendMaps(container, item) {
  const url = mapsUrl(item.latitud, item.longitud);
  if (url) appendLink(container, url, 'Ver ubicación en el mapa');
}
async function changeMunicipality() {
  const token = ++municipalityRequest;
  ++searchRequest;
  form.classList.remove('is-loading');
  submit.textContent = 'Buscar actividades';
  document.querySelector('#retry-search').hidden = true;
  const name = municipio.value;
  document.querySelector('#past-section').hidden = !name;
  document.querySelector('#past-cards').replaceChildren();
  document.querySelector('#more-past').hidden = true;
  document.querySelector('#past-status').textContent = 'Cargando archivo…';
  document.querySelector('#context-title').textContent = name ? 'Tu municipio: ' + name : 'Empieza por tu municipio';
  const dated = datedMunicipalities.has(name);
  document.querySelectorAll('.weekly-control').forEach(node => {
    node.hidden = !dated;
    if (node.matches('input,select,button,fieldset')) node.disabled = !dated;
    node.querySelectorAll('input,select,button').forEach(control => { control.disabled = !dated; });
  });
  document.querySelector('#results').hidden = !name;
  document.querySelector('#weekly-heading').hidden = true;
  document.querySelector('#additional-section').hidden = true;
  document.querySelector('#annual-offer').hidden = true;
  document.querySelector('#active-filters').replaceChildren();
  cards.replaceChildren();
  document.querySelector('#places-section').hidden = false;
  document.querySelector('#more-places').hidden = true;
  selectedPlaceTags.clear();
  placeTagCatalog = [];
  document.querySelector('#place-tag-options').replaceChildren();
  document.querySelector('#selected-place-tags').replaceChildren();
  document.querySelector('#tag-filter-count').textContent = 'Sin etiquetas seleccionadas';
  document.querySelector('#place-tag-fieldset').disabled = true;
  document.querySelector('#clear-place-filters').disabled = true;
  document.querySelector('#place-type').disabled = true;
  document.querySelector('#place-district').disabled = true;
  status.textContent = !name ? 'Elige tu municipio para ver la información disponible.' : dated ? 'Elige tus preferencias para preparar tu semana.' : 'Aquí puedes consultar la oferta anual. La fuente no publica actividades con fecha y hora para preparar una semana.';
  if (!name) { document.querySelector('#places-status').textContent = 'Elige tu municipio arriba para consultar los lugares y recursos.'; document.querySelector('#place-cards').replaceChildren(); return; }
  document.querySelector('#places-status').textContent = 'Cargando lugares…';
  document.querySelector('#place-cards').replaceChildren();
  await Promise.all([renderAnnualOffer(name, token), loadPlaces(name, token), loadPastEvents(name, token)]);
}
municipio.addEventListener('change', changeMunicipality);

async function loadPlaces(name, token) {
  try {
    const [data, centreData] = await Promise.all([request('/api/places?municipio=' + encodeURIComponent(name)), CentreUI.ready]);
    if (token !== municipalityRequest) return;
    places = data.places.map(p => ({...p, centreInfo:centreData[p.id]}));
    placeLimit = 6;
    const types = document.querySelector('#place-type');
    types.replaceChildren(element('option', 'Todos los tipos')); types.firstChild.value = '';
    [...new Set(places.map(p => p.tipo))].sort().forEach(type => {
      const option = element('option', `${type} (${places.filter(p => p.tipo === type).length})`);
      option.value = type; types.append(option);
    });
    types.disabled = !places.length;
    const districts = document.querySelector('#place-district');
    districts.replaceChildren(element('option', 'Todos los distritos')); districts.firstChild.value = '';
    [...new Set(places.map(p => p.distrito).filter(Boolean))].sort().forEach(d => districts.append(element('option', d)));
    districts.disabled = !places.length;
    if (!preferencesReady && savedPreferences.municipio === name) {
      if ([...types.options].some(o => o.value === savedPreferences.placeType)) types.value = savedPreferences.placeType;
      if ([...districts.options].some(o => o.value === savedPreferences.district)) districts.value = savedPreferences.district;
    }
    placeTagCatalog = [...new Map(places.flatMap(p => p.centreInfo?.tags || []).map(t => [t.id,t])).values()].sort((a,b) => a.label.localeCompare(b.label,'es'));
    if (!preferencesReady && savedPreferences.municipio === name && Array.isArray(savedPreferences.placeTags)) {
      selectedPlaceTags = new Set(savedPreferences.placeTags.filter(id => placeTagCatalog.some(t => t.id === id)));
    }
    buildPlaceTagFilters();
    renderPlaces();
  } catch {
    if (token === municipalityRequest) document.querySelector('#places-status').textContent = 'No se pudieron cargar los lugares. Vuelve a elegir el municipio para intentarlo de nuevo.';
  }
}
function renderPlaces() {
  const container = document.querySelector('#place-cards'); container.replaceChildren();
  const district = document.querySelector('#place-district').value;
  const type = document.querySelector('#place-type').value;
  const base = places.filter(p => (!district || p.distrito === district) && (!type || p.tipo === type));
  const filtered = base.filter(p => hasPlaceTags(p, selectedPlaceTags));
  updatePlaceTagFilters(base);
  document.querySelector('#clear-place-filters').disabled = !district && !type && !selectedPlaceTags.size;
  document.querySelector('#places-status').textContent = places.length
    ? filtered.length + ' lugares coinciden · Mostrando ' + Math.min(placeLimit, filtered.length) + '. Consulta la ficha completa en otra pestaña.'
    : 'Todavía no tenemos lugares incorporados para este municipio. Puedes consultar las fuentes desde el menú.';
  document.querySelector('#more-places').hidden = filtered.length <= placeLimit;
  if (places.length && !filtered.length) container.append(element('p', 'No hay lugares con esta combinación. Quita alguna etiqueta o cambia el tipo o distrito. También puedes limpiar todos los filtros.', 'empty-state'));
  const types = {
    'Centro municipal de mayores': {icon:'⌂', tone:'centre'},
    'Área para mayores': {icon:'♧', tone:'outdoor'},
    'Equipamiento para mayores': {icon:'♡', tone:'equipment'},
    'Área deportiva': {icon:'↗', tone:'sport'}
  };
  filtered.slice(0, placeLimit).forEach(place => {
    const kind = types[place.tipo] || {icon:'⌖', tone:'outdoor'};
    const card = element('article', undefined, 'place-card place-' + kind.tone);
    const icon = element('span', undefined, 'place-icon'); icon.append(placeIcon(kind.tone)); icon.setAttribute('aria-hidden', 'true');
    const title = element('div', undefined, 'place-preview');
    title.append(element('span', place.tipo, 'place-type'), element('h3', place.nombre));
    title.append(element('p', [place.direccion, place.distrito || place.municipio].filter(Boolean).join(' · ') || 'Dirección sin publicar', 'place-address'));
    const header = element('div', undefined, 'place-header');
    header.append(icon, title);
    card.append(header);
    if (place.tipo === 'Centro municipal de mayores') {
      const overview = element('div', undefined, 'centre-overview');
      overview.append(element('p', 'Qué encontrarás', 'centre-overview-title'));
      const tags = [...(place.centreInfo?.tags || [])].sort((a,b) => Number(selectedPlaceTags.has(b.id))-Number(selectedPlaceTags.has(a.id)));
      if (tags.length) CentreUI.tags(overview, tags);
      else overview.append(element('p', 'Servicios sin resumir. Consulta la descripción completa.', 'centre-tags-note'));
      overview.append(element('p', 'Según la descripción publicada' + (tags.length > 6 ? ' · +' + (tags.length - 6) + ' en la ficha' : ''), 'centre-tags-note'));
      card.append(overview);
    }
    const highlights = element('div', undefined, 'place-highlights');
    const permanent = element('span', 'Lugar permanente', 'place-chip');
    highlights.append(permanent);
    if (place.telefono) {
      const phone = element('a', 'Llamar · ' + place.telefono, 'place-phone');
      const digits = place.telefono.replace(/[^+0-9]/g, '');
      if (/^\+?\d{9,15}$/.test(digits)) { phone.href = 'tel:' + digits; highlights.append(phone); }
    }
    highlights.append(VTMPlans.button(place, 'place'));
    card.append(highlights);
    appendMapPreview(card, place);
    card.append(CentreUI.detailLink(place));
    container.append(card);
  });
}
document.querySelector('#place-district').addEventListener('change', () => { placeLimit = 6; renderPlaces(); });
document.querySelector('#place-type').addEventListener('change', () => { placeLimit = 6; renderPlaces(); });
document.querySelector('#more-places').addEventListener('click', () => { placeLimit += 6; renderPlaces(); });

// Provisional experience: local preferences, navigation and actionable empty states.
const preferenceKey = 'vtm.preferences.v1';
let preferencesReady = false;
let catalogReady = false;
let catalogToday = '';
let activeView = 'activities';
const savedPreferences = readPreferences();
function readPreferences() {
  try {
    const value = JSON.parse(localStorage.getItem(preferenceKey) || '{}');
    return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
  } catch { return {}; }
}
function restorePreferences(data) {
  catalogToday = data.today;
  if ([...municipio.options].some(o => o.value === savedPreferences.municipio)) municipio.value = savedPreferences.municipio;
  for (const [selector, key] of [['#intereses','interests'],['#days','days']]) {
    const values = Array.isArray(savedPreferences[key]) ? savedPreferences[key].map(String) : [];
    document.querySelectorAll(selector + ' input').forEach(input => { input.checked = values.includes(input.value); });
  }
  const moment = document.querySelector('#moment');
  if ([...moment.options].some(o => o.value === savedPreferences.moment)) moment.value = savedPreferences.moment;
  document.querySelector('#accessible').checked = savedPreferences.accessible === true;
  document.querySelector('#free-only').checked = savedPreferences.free === true;
  if(['todos','mayores','general'].includes(savedPreferences.audience))document.querySelector('#audience').value=savedPreferences.audience;
  document.querySelector('#step-free').checked=savedPreferences.stepFree===true;
  const dateValue = savedPreferences.week;
  if (typeof dateValue === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dateValue) && !Number.isNaN(Date.parse(dateValue)) && new Date(dateValue).toISOString().slice(0,10) === dateValue && dateValue >= data.today) document.querySelector('#week').value = dateValue;
  if (municipio.value) document.querySelector('#preferences-note').textContent = 'Hemos recuperado tus preferencias. Se guardan solo en este navegador.';
}
function savePreferences() {
  if (!preferencesReady) return;
  const prefs = {
    municipio: municipio.value,
    interests: [...intereses.querySelectorAll(':checked')].map(x => x.value),
    days: [...document.querySelectorAll('#days :checked')].map(x => x.value),
    moment: document.querySelector('#moment').value, week: document.querySelector('#week').value,
    audience:document.querySelector('#audience').value, stepFree:document.querySelector('#step-free').checked,
    accessible: document.querySelector('#accessible').checked, free: document.querySelector('#free-only').checked,
    placeType: document.querySelector('#place-type').disabled ? '' : document.querySelector('#place-type').value,
    district: document.querySelector('#place-district').disabled ? '' : document.querySelector('#place-district').value,
    placeTags: [...selectedPlaceTags],
    view: activeView
  };
  try { localStorage.setItem(preferenceKey, JSON.stringify(prefs)); }
  catch { document.querySelector('#preferences-note').textContent = 'Puedes usar la aplicación, pero este navegador no permite guardar tus preferencias.'; }
}
function setView(view, updateHash = true) {
  activeView = ['places','plans'].includes(view) ? view : 'activities';
  document.querySelector('#plans-view').hidden = activeView !== 'plans';
  if (activeView === 'plans') VTMPlans.render();
  document.querySelector('#activities-view').hidden = activeView !== 'activities';
  document.querySelector('#places-view').hidden = activeView !== 'places';
  document.querySelectorAll('[data-view]').forEach(button => button.setAttribute('aria-pressed', button.dataset.view === activeView));
  document.querySelectorAll('.site-header a[href="#planner"],.site-header a[href="#places-section"],.site-header a[href="#my-plans"]').forEach(link => {
    const selected = link.hash === (activeView === 'plans' ? '#my-plans' : activeView === 'places' ? '#places-section' : '#planner');
    link.classList.toggle('active', selected);
    if (selected) link.setAttribute('aria-current','page'); else link.removeAttribute('aria-current');
  });
  if (updateHash) history.replaceState(null, '', activeView === 'plans' ? '#my-plans' : activeView === 'places' ? '#places-section' : '#planner');
  savePreferences();
}
document.querySelectorAll('[data-view]').forEach(button => button.addEventListener('click', () => setView(button.dataset.view)));
document.querySelectorAll('a[href="#planner"],a[href="#places-section"],a[href="#my-plans"],a[href="#explore"]').forEach(link => link.addEventListener('click', () => setView(link.hash === '#my-plans' ? 'plans' : link.hash === '#places-section' ? 'places' : 'activities', false)));
window.addEventListener('hashchange', () => {
  if (['#planner','#places-section','#my-plans'].includes(location.hash)) setView(location.hash === '#my-plans' ? 'plans' : location.hash === '#places-section' ? 'places' : 'activities', false);
});
form.addEventListener('change', event => {
  searchRequest++;submit.disabled=false;submit.textContent='Buscar actividades';form.classList.remove('is-loading');
  savePreferences();
  if (datedMunicipalities.has(municipio.value)) {
    document.querySelector('#results').hidden = true;
    status.textContent = 'Preferencias actualizadas. Pulsa Buscar actividades para ver tu plan.';
    if(event.target.id==='audience'){renderPastEvents();if(intereses.querySelector(':checked'))form.requestSubmit();else status.textContent='Público actualizado. Elige al menos un tipo de actividad y pulsa Buscar actividades.';}
  }
});
municipio.addEventListener('change', savePreferences);
['#place-type','#place-district'].forEach(id => document.querySelector(id).addEventListener('change',savePreferences));
document.querySelector('#forget-preferences').addEventListener('click', () => {
  try { localStorage.removeItem(preferenceKey); localStorage.removeItem('vtm.accessibility.v1'); } catch {}
  location.assign(location.pathname);
});
document.querySelector('#retry-search').addEventListener('click', () => {
  if (!catalogReady) location.reload(); else form.requestSubmit();
});
function displayDate(value) {
  const day = String(value).slice(0,10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return 'sin fecha publicada';
  const parsed = new Date(day + 'T12:00:00');
  return Number.isNaN(parsed.getTime()) ? 'sin fecha publicada' : new Intl.DateTimeFormat('es-ES',{day:'numeric',month:'long',year:'numeric'}).format(parsed);
}
function interestExplanation(item) {
  const chosen = new Set([...intereses.querySelectorAll(':checked')].map(x => x.value));
  const matches = (item.intereses_lista || []).filter(x => chosen.has(x)).map(x => labels[x] || x);
  return matches.length ? 'Coincide con: ' + matches.join(', ') : 'Según tus preferencias';
}
function addSearchSuggestions(container) {
  const actions = element('div',undefined,'empty-actions');
  const button = (text, action) => {
    const node = element('button',text,'secondary'); node.type = 'button';
    node.addEventListener('click', () => { action(); savePreferences(); form.requestSubmit(); });
    actions.append(node);
  };
  button('Ver toda la semana', () => {
    document.querySelectorAll('#days input').forEach(x => { x.checked = false; });
    document.querySelector('#moment').value = 'cualquiera';
  });
  button('Explorar todos los intereses', () => document.querySelectorAll('#intereses input').forEach(x => { x.checked = true; }));
  container.append(actions,element('p','Se mantienen tus preferencias de gratuidad y accesibilidad. También puedes elegir otra fecha.','action-help'));
}

function affinityGrade(score) {
  if (typeof score !== 'number' || !Number.isFinite(score) || score < 0 || score > 100) {
    return {grade:'—', label:'sin calcular', points:null};
  }
  const grade = score >= 80 ? 'A' : score >= 60 ? 'B' : score >= 40 ? 'C' : score >= 20 ? 'D' : 'E';
  const labels = {A:'muy alta', B:'alta', C:'media', D:'baja', E:'muy baja'};
  return {grade, label:labels[grade], points:score};
}

function mapEmbedUrl(latitude, longitude) {
  if (!mapsUrl(latitude, longitude)) return null;
  const lat = Number(latitude), lon = Number(longitude);
  const bbox = [Math.max(-180,lon-.006), Math.max(-90,lat-.003), Math.min(180,lon+.006), Math.min(90,lat+.003)];
  return 'https://www.openstreetmap.org/export/embed.html?bbox=' + encodeURIComponent(bbox.join(',')) + '&layer=mapnik&marker=' + encodeURIComponent(lat + ',' + lon);
}
function appendMapPreview(container, item) {
  const precise = mapEmbedUrl(item.latitud, item.longitud);
  const municipalityOnly = !precise && !item.direccion;
  const address = [item.direccion, item.municipio].filter(Boolean).join(', ');
  const query = address ? address + ', Comunidad de Madrid, España' : '';
  const googleUrl = mapsUrl(item.latitud, item.longitud) || (query ? 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(query) : null);
  const embed = precise || (query ? 'https://maps.google.com/maps?q=' + encodeURIComponent(query) + '&z=' + (municipalityOnly ? '12' : '16') + '&output=embed' : null);
  const section = element('section', undefined, 'activity-map');
  section.setAttribute('aria-label', 'Ubicación de ' + item.nombre);
  section.append(element('h4', municipalityOnly ? 'Mapa del municipio' : 'Dónde es', 'map-heading'));
  if (municipalityOnly) section.append(element('p', 'Vista general de ' + (item.municipio || 'la zona') + '. Sede del taller o actividad sin confirmar.', 'map-scope-note'));
  else if (!precise) section.append(element('p', 'Ubicación buscada por dirección. Confirma el lugar en la ficha oficial.', 'map-scope-note'));
  if (embed) {
    const preview = element('div', undefined, 'map-preview');
    const frame = element('iframe');
    frame.src = embed;
    frame.title = 'Vista previa de la ubicación de ' + item.nombre;
    frame.loading = 'lazy';
    frame.referrerPolicy = 'no-referrer';
    frame.tabIndex = -1;
    frame.setAttribute('aria-hidden', 'true');
    const link = element('a', undefined, 'map-preview-link');
    link.href = googleUrl; link.target = '_blank'; link.rel = 'noopener noreferrer';
    link.setAttribute('aria-label', 'Abrir ubicación de ' + item.nombre + ' en Google Maps (nueva pestaña)');
    link.append(element('span', 'Ver en Google Maps ↗', 'map-preview-label'));
    preview.append(frame, link);
    section.append(preview);
    const credit = element('p', undefined, 'map-credit');
    credit.append(document.createTextNode('Mapa: '));
    appendLink(credit, precise ? 'https://www.openstreetmap.org/copyright' : 'https://maps.google.com/', precise ? '© OpenStreetMap' : 'Google Maps');
    section.append(credit);
  } else {
    section.append(element('p', 'No hay coordenadas publicadas para mostrar una vista previa.', 'map-unavailable'));
  }
  const footer = element('div', undefined, 'map-footer');
  const addressBlock = element('div');
  addressBlock.append(element('p', item.centro || (municipalityOnly ? 'Municipio · sede sin confirmar' : 'Dirección publicada'), 'map-venue'), element('p', address || 'Dirección sin publicar', 'map-address'));
  footer.append(addressBlock);
  if (googleUrl) {
    appendLink(footer, googleUrl, municipalityOnly ? 'Ver municipio en Google Maps ↗' : 'Abrir Google Maps ↗');
    footer.lastElementChild.classList.add('map-open');
  }
  section.append(footer);
  container.append(section);
}

function archivedEvents(items, today) {
  return items.filter(item => !item.demo && /^\d{4}-\d{2}-\d{2}$/.test(item.fecha) &&
    !Number.isNaN(Date.parse(item.fecha)) && new Date(item.fecha).toISOString().slice(0,10) === item.fecha && item.fecha < today)
    .sort((a,b) => b.fecha.localeCompare(a.fecha) || (b.hora_inicio || '').localeCompare(a.hora_inicio || ''));
}
async function loadPastEvents(name, token) {
  try {
    const data = await request('/api/activities?municipio=' + encodeURIComponent(name));
    if (token !== municipalityRequest) return;
    pastEvents = archivedEvents(data.activities, catalogToday);
    pastLimit = 3;
    renderPastEvents();
  } catch {
    if (token === municipalityRequest) document.querySelector('#past-status').textContent = 'No se pudo cargar el archivo. Vuelve a elegir el municipio para intentarlo de nuevo.';
  }
}
function renderPastEvents() {
  const audience=document.querySelector('#audience').value;
  const filtered=pastEvents.filter(item=>audience==='todos'||item.publico_objetivo===audience);
  const publicLabel={todos:'todos los públicos',mayores:'personas mayores',general:'público general'}[audience];
  document.querySelector('#past-status').textContent=filtered.length?`${filtered.length} actividades pasadas para ${publicLabel} · Mostrando ${Math.min(pastLimit,filtered.length)}. Más recientes primero.`:'No hay actividades pasadas para este público en el catálogo del municipio.';
  const list=document.querySelector('#past-cards');list.replaceChildren();
  if(filtered.length)render(filtered.slice(0,pastLimit),list,true,true);
  document.querySelector('#more-past').hidden=pastLimit>=filtered.length;
}
document.querySelector('#more-past').addEventListener('click', () => { pastLimit += 3; renderPastEvents(); });
function placeIcon(kind) {
  const paths = {
    centre: 'M3 10 12 3l9 7v11H3ZM9 21v-8h6v8M7 10h.01M17 10h.01',
    outdoor: 'M12 3 5 12h4l-5 6h16l-5-6h4ZM12 18v4',
    equipment: 'M5 3v18M19 3v18M5 7h14M5 12h14M5 17h14',
    sport: 'M4 12h16M6 7v10M3 9v6M18 7v10M21 9v6'
  };
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('fill', 'none'); svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '1.7'); svg.setAttribute('stroke-linecap', 'round'); svg.setAttribute('stroke-linejoin', 'round');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', paths[kind] || paths.outdoor); svg.append(path);
  return svg;
}

function hasPlaceTags(place, selected) {
  const available = new Set((place.centreInfo?.tags || []).map(t => t.id));
  return [...selected].every(id => available.has(id));
}
function buildPlaceTagFilters() {
  const container = document.querySelector('#place-tag-options'); container.replaceChildren();
  document.querySelector('#place-tag-fieldset').disabled = !placeTagCatalog.length;
  if (!placeTagCatalog.length) container.append(element('li','No hay etiquetas disponibles para este municipio.'));
  placeTagCatalog.forEach(tag => {
    const li = element('li',undefined,CentreUI.tone(tag.icon));
    const label = element('label');
    const input = element('input');input.type='checkbox';input.value=tag.id;input.checked=selectedPlaceTags.has(tag.id);
    const count = element('span',undefined,'tag-option-count');
    label.append(input,CentreUI.icon(tag.icon),element('span',tag.label),count);li.append(label);container.append(li);
    input.addEventListener('change',()=>{
      if(input.checked) selectedPlaceTags.add(tag.id); else selectedPlaceTags.delete(tag.id);
      placeLimit=6;renderPlaces();savePreferences();
    });
  });
}
function updatePlaceTagFilters(base) {
  document.querySelector('#tag-filter-count').textContent = selectedPlaceTags.size ? selectedPlaceTags.size+' seleccionadas' : 'Sin etiquetas seleccionadas';
  document.querySelectorAll('#place-tag-options input').forEach(input=>{
    const others = new Set([...selectedPlaceTags].filter(id=>id!==input.value));others.add(input.value);
    const count=base.filter(p=>hasPlaceTags(p,others)).length;
    input.checked=selectedPlaceTags.has(input.value);
    input.disabled=!count&&!input.checked;
    input.closest('label').querySelector('.tag-option-count').textContent='('+count+')';
  });
  const active=document.querySelector('#selected-place-tags');active.replaceChildren();
  placeTagCatalog.filter(t=>selectedPlaceTags.has(t.id)).forEach(tag=>{
    const button=element('button',undefined,'selected-tag '+CentreUI.tone(tag.icon));button.type='button';
    button.append(CentreUI.icon(tag.icon),element('span',tag.label),element('span','×'));
    button.setAttribute('aria-label','Quitar filtro '+tag.label);
    button.addEventListener('click',()=>{selectedPlaceTags.delete(tag.id);placeLimit=6;renderPlaces();savePreferences();document.querySelector('.place-tag-filter summary').focus();});active.append(button);
  });
}
document.querySelector('#clear-place-filters').addEventListener('click',()=>{
  document.querySelector('#place-type').value='';document.querySelector('#place-district').value='';selectedPlaceTags.clear();placeLimit=6;renderPlaces();savePreferences();document.querySelector('#place-type').focus();
});
