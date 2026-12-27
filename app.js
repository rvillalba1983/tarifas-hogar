const eur = (n, dec = 0) => Math.abs(n).toLocaleString('es-ES', {useGrouping: 'always', minimumFractionDigits: dec, maximumFractionDigits: dec}) + ' €';
const precio = (cat, c) => cat === 'banco' ? (Math.round(c) < 0 ? `Ganas ${eur(c)} al año` : `${eur(c)} al año`)
  : cat === 'seguro' ? `${eur(c)} al año` : `${eur(c / 12, 2)} al mes`;

// Pantallas: cada sección es una vista y la dirección (#luz, #gas…) dice cuál se ve.
const vistas = [...document.querySelectorAll('.vista')];
const titulo = document.title;
function muestra(mueveFoco) {
  const id = location.hash.slice(1);
  if (id === 'contenido') return;
  const vista = vistas.find(v => v.id === id) || vistas[0];
  vistas.forEach(v => v.hidden = v !== vista);
  document.querySelectorAll('.menu a').forEach(a => {
    if (a.hash === '#' + vista.id) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  const h = vista.querySelector('h1');
  document.title = vista === vistas[0] ? titulo : `${h.textContent.trim()} | Tarifas del hogar`;
  scrollTo({top: 0, behavior: 'instant'});
  if (mueveFoco) h.focus({preventScroll: true});
}
addEventListener('hashchange', () => muestra(true));
muestra(false);

// Hogar tipo elegido en cada apartado.
document.querySelectorAll('.perfiles').forEach(f => {
  const pinta = () => {
    const id = f.querySelector('input:checked').value;
    f.parentElement.querySelectorAll('.panel').forEach(p => p.hidden = p.id !== 'p-' + id);
  };
  f.addEventListener('change', pinta);
  pinta();
});

// Ahorro según lo que se tiene ahora.
document.querySelectorAll('.panel').forEach(p => {
  const lista = p.querySelector('select'), caja = p.querySelector('.importe'), campo = caja.querySelector('input');
  const titular = p.querySelector('.titular'), detalle = p.querySelector('.detalle'), barras = p.querySelector('.barras');
  const mejor = +p.dataset.mejor, cat = p.dataset.cat;
  function pinta() {
    const otro = lista.value === 'otro', vacio = otro && campo.value === '';
    caja.hidden = !otro;
    barras.hidden = vacio;
    if (vacio) {
      titular.textContent = 'Escribe lo que pagas';
      detalle.textContent = 'Te decimos si compensa cambiar.';
      return;
    }
    const ahora = otro ? campo.value * campo.dataset.veces : +lista.value, ahorro = ahora - mejor;
    if (lista.selectedOptions[0].dataset.id === p.dataset.mejorId) {
      titular.textContent = 'No cambies';
      detalle.textContent = 'Ya tienes la más barata con un servicio parecido.';
    } else if (ahorro < 1) {
      titular.textContent = 'No cambies por precio';
      detalle.textContent = 'Pagas lo mismo o menos que con nuestra propuesta.';
    } else {
      titular.textContent = `Ahorras ${eur(ahorro)} al año`;
      detalle.textContent = `Cámbiate a ${p.dataset.nombre}.`;
    }
    const tope = Math.max(ahora, mejor, 1);
    [[barras.children[0], ahora], [barras.children[1], mejor]].forEach(([b, c]) => {
      b.querySelector('strong').textContent = precio(cat, c);
      b.querySelector('i').style.width = Math.max(c, 0) / tope * 100 + '%';
    });
  }
  let espera;
  lista.addEventListener('change', () => { pinta(); if (lista.value === 'otro') campo.focus(); });
  campo.addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(pinta, 400); });
  pinta();
});

const rev = document.querySelector('.revision');
if (Date.now() - new Date(rev.dataset.fecha) > 20 * 864e5) rev.append(' Han pasado más de 20 días: confirma los precios antes de decidir.');

// App instalable y sin conexión.
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js');
const instalar = document.querySelector('#instalar');
let aviso;
addEventListener('beforeinstallprompt', e => { e.preventDefault(); aviso = e; instalar.hidden = false; });
instalar.addEventListener('click', async () => { instalar.hidden = true; await aviso.prompt(); });
addEventListener('appinstalled', () => instalar.hidden = true);
const sin = document.querySelector('.sin-conexion');
function red() {
  sin.hidden = navigator.onLine;
  sin.textContent = navigator.onLine ? '' : 'Sin conexión. Ves los precios guardados en tu última visita.';
}
addEventListener('online', red); addEventListener('offline', red); red();
