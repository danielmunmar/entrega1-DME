function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function appendLink(container, raw, text) {
  try {
    const url = new URL(raw);
    if (!['https:', 'http:'].includes(url.protocol)) return;
    const link = element('a', text); link.href = url.href; link.target = '_blank'; link.rel = 'noopener noreferrer'; container.append(link);
  } catch { /* Missing official field: no invented link. */ }
}

function sourceDate(value) {
  if (!value) return 'No consta';
  if (typeof value === 'number') return String(value);
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value.split('-').reverse().join('/');
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'No consta' : new Intl.DateTimeFormat('es-ES', {
    day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'Europe/Madrid'
  }).format(date);
}

async function loadSources() {
  const container = document.querySelector('#source-list');
  try {
    const response = await fetch('/api/sources');
    if (!response.ok) throw new Error('No se pudieron cargar las fuentes.');
    const data = await response.json();
    container.replaceChildren();
    const states = {integrated:'Integrada en la aplicación', service:'Servicio externo integrado', reference_only:'Solo referencia', planned:'Prevista: aún sin registros'};
    [...data.sources, ...(data.additional_sources || [])].forEach(source => {
      const card = element('article', undefined, 'source-card');
      const badge = element('span', states[source.estado] || source.estado, 'source-state');
      if (!['integrated','service'].includes(source.estado)) badge.classList.add('source-state-pending');
      card.append(badge, element('h3', source.nombre), element('p', source.papel, 'source-role'));
      const original = ['300107-0-agenda', '200337-0-centros'].some(id => source.url.includes(id));
      card.append(element('p', source.relacion_propuesta || (original ? 'Incluida en la propuesta' : 'Catálogo oficial complementario ya incorporado al proyecto'), 'source-origin'));
      const facts = element('dl', undefined, 'source-facts');
      [['Responsable',source.organismo],['Cobertura',source.cobertura]].forEach(([label,value]) => {
        const row = element('div'); row.append(element('dt',label), element('dd',value)); facts.append(row);
      });
      (source.estado === 'service' ? [] : [['Descargado para esta aplicación',source.descargado_el],['Actualización declarada por la fuente',source.actualizado_en_origen],['Año de la oferta anual',source.anio_oferta]]).forEach(([label,value]) => {
        if (label === 'Año de la oferta anual' && !value) return;
        const row = element('div');
        const text = sourceDate(value);
        row.append(element('dt',label),element('dd',text)); facts.append(row);
      });
      card.append(facts);
      appendLink(card, source.url, 'Consultar fuente oficial ↗');
      container.append(card);
    });
  } catch {
    container.replaceChildren(element('p', 'No se pudieron cargar las fuentes. Recarga la página para intentarlo de nuevo.', 'empty-state'));
  }
}
loadSources();

async function loadStorage() {
  const container = document.querySelector('#storage-status');
  try {
    const response = await fetch('/api/storage');
    if (!response.ok) throw new Error('Almacén no disponible');
    const storage = await response.json();
    if (storage.backend === 'csv') {
      container.textContent = 'Almacén activo: archivos CSV y GeoJSON.';
      return;
    }
    const details = element('dl', undefined, 'source-facts');
    const labels = {activities:'Actividades', places:'Lugares', workshops:'Talleres',
                    demographics:'Distritos con demografía'};
    for (const [key, label] of Object.entries(labels)) {
      const row = element('div');
      row.append(element('dt', label), element('dd', String(storage.counts[key] ?? 'Sin datos')));
      details.append(row);
    }
    container.replaceChildren(element('p', 'Almacén activo: MongoDB.'));
    if (storage.replica_set) {
      const primary = storage.primary_available ? 'Primario disponible.' : 'Primario no disponible.';
      container.append(element('p', `Conjunto de réplicas: ${storage.replica_set} · ${storage.members} miembros. ${primary}`));
    }
    if (storage.activities_checked_at) {
      const date = new Intl.DateTimeFormat('es-ES', {
        dateStyle:'medium', timeStyle:'short', timeZone:'Europe/Madrid'
      }).format(new Date(storage.activities_checked_at));
      container.append(element('p', `Última comprobación de las agendas: ${date} (Madrid).`));
    }
    container.append(details);
  } catch {
    container.textContent = 'No se pudo consultar el estado del almacén.';
  }
}
loadStorage();
