# Tarifas del hogar

Web estática en español (GitHub Pages, rama `main`): https://rvillalba1983.github.io/tarifas-hogar/
Es genérica: usa hogares tipo. No publiques nunca datos, contratos ni consumos del dueño.

- `datos/tarifas.json`: hogares tipo y tarifas. Se edita en cada revisión, siguiendo `ACTUALIZAR.md`.
- `datos/multi.json`: suscripciones que juntan varios servicios, multigimnasio y bancos con extras. También se edita en cada revisión.
- `datos/historial.json`: lo escribe el script; sirve para «Qué cambia en esta revisión».
- `scripts/construir.py`: comprueba los datos, calcula el coste medio de dos años y genera `index.html` con `scripts/plantilla.html`. No edites `index.html` a mano.
- Las revisiones son los días 2 y 17. Si cambian, cambia también `proxima()` en `construir.py`.
- `scripts/comprobar.py` y `.github/workflows/comprobar.yml`: comprobación de precios sin IA, los días 2 y 17 a las 5:23 UTC. Nunca cambia un precio: lo que no encuentra queda en `datos/comprobacion.json`.
- `app.js` (pantallas y ahorro), `sw.js` (sin conexión) y `manifest.webmanifest` forman la PWA. Mantén la accesibilidad WCAG 2.2 AA en claro y oscuro.
