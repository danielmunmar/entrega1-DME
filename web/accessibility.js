const accessibilityKey = 'vtm.accessibility.v1';
let accessibility = {};
try { accessibility = JSON.parse(localStorage.getItem(accessibilityKey) || '{}') || {}; } catch {}
if (typeof accessibility !== 'object' || Array.isArray(accessibility)) accessibility = {};
function applyAccessibility() {
  document.body.classList.toggle('contrast', accessibility.contrast === true);
  document.body.classList.toggle('large-text', accessibility.large === true);
  document.querySelector('#contrast').setAttribute('aria-pressed', accessibility.contrast === true);
  document.querySelector('#contrast').title = accessibility.contrast === true ? 'Desactivar contraste alto' : 'Activar contraste alto';
  document.querySelector('#text-size').setAttribute('aria-pressed', accessibility.large === true);
}
[['#contrast','contrast'],['#text-size','large']].forEach(([selector,key]) => {
  document.querySelector(selector).addEventListener('click', () => {
    accessibility[key] = accessibility[key] !== true;
    applyAccessibility();
    try { localStorage.setItem(accessibilityKey,JSON.stringify(accessibility)); } catch {}
  });
});
applyAccessibility();
