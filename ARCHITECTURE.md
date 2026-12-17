# OminousEyeCV · Cómo funciona

CV web de Alejandro Díaz Benjumea: **https://alejandro-diaz-benjumea.pages.dev**

Generador estático en Go, publicado en Cloudflare Pages, con la infraestructura en Terraform (estado en HCP Terraform) y CI/CD en GitHub Actions. Coste de alojamiento: 0.

## 1. Estructura del repositorio

```
content/content.json        ← todo el texto: experiencia, certificaciones, barras de nivel, "cómo está hecha"
templates/index.html.tmpl   ← estructura HTML de la página
static/style.css            ← diseño
static/app.js               ← idioma, pestañas, barras y posición del ojo según el scroll
static/pcb.js               ← fondo: placa de circuito que cae como el código de Matrix
static/machine.js           ← el ojo en 3D con three.js (compilado; la fuente está en tools/machine)
static/headers.txt          ← cabeceras de seguridad (plantilla de _headers)
static/icons/*.svg          ← iconos de tecnologías (Simple Icons CC0, Devicon MIT y propios)
static/fonts/               ← fuentes autoalojadas (Rakkas, Atkinson Hyperlegible Next, OFL)
main.go                     ← generador: orquesta el build y escribe dist/
content.go                  ← tipos de content.json y su carga
render.go                   ← plantilla HTML, funciones e iconos en línea
seam.go                     ← cortes entre secciones (heridas grapadas en SVG) y títulos rajados
headers.go                  ← hashes CSP de los scripts, _headers
generator_test.go           ← tests del generador (go test ./...)
tools/render-assets.js      ← og.png, eye.webp y favicons
tools/machine/              ← fuente del ojo; `npm run build` genera static/machine.js
tools/deploy/               ← Wrangler fijado a una versión exacta (package.json + package-lock.json)
tools/ci/                   ← zizmor (requirements.txt con hashes) y govulncheck (go.mod) fijados
docs/                       ← GIF y captura del README
VERSION                     ← versión publicada (v3, v3.1, v3.1.1…)
LICENSE                     ← MIT (fuentes OFL, iconos CC0/MIT)
infra/main.tf               ← Terraform: proyecto de Cloudflare Pages
.github/workflows/deploy.yml← CI/CD
.github/workflows/tag.yml   ← crea la etiqueta de versión cuando cambia VERSION en main
.github/dependabot.yml      ← actualizaciones automáticas de dependencias
```

El contenido está separado del diseño: para cambiar un texto o un porcentaje solo se toca `content.json`; los colores son las variables del principio de `style.css`.

## 2. El generador (`main.go` y compañía)

`go run .` hace lo siguiente:

1. Lee `content.json`, con cada texto en español e inglés.
2. Rellena la plantilla HTML. Cada texto se escribe dos veces (`data-lang="es"` y `data-lang="en"`) y los iconos SVG se insertan en línea.
3. Escribe en `dist/`: `index.html`, `style.css`, `app.js`, `machine.js` y `_headers` (seguridad).
4. Calcula el hash SHA-256 del script en línea del HTML y lo añade a la Content-Security-Policy, de modo que el navegador solo ejecuta ese script y ninguno inyectado.

El resultado es una web estática: archivos fijos, sin servidor ni base de datos.

## 3. En el navegador (`app.js`)

- **Idioma:** el HTML trae los dos idiomas y el CSS oculta uno según `<html lang>`. Por defecto, inglés; el botón cambia y el navegador lo recuerda.
- **Ojo (`machine.js`):** un único canvas fijo detrás del texto. Geometría y texturas (venas, fibras, iris) se calculan en el navegador; no hay modelo ni imagen que descargar. El ojo sigue al puntero, la pupila se abre al acercarse y los músculos se recalculan en cada fotograma para seguir unidos al globo. Solo se dibuja con la portada o Babylonia en pantalla, y baja la resolución si el equipo no da más de sí.
- **Disco:** anillo de acero alrededor del ojo con una sección por sector. Se arrastra o se toca, y la de arriba es la elegida. Comparte estado con los botones de la portada y las pestañas de experiencia (`choose` en `app.js`), que son la vía accesible por teclado.
- **Babylonia:** la posición del scroll es el único estado. Primero desmonta el ojo y luego recorre las nueve piezas de `Lab.Layers`, en el mismo orden que las partes de `machine.js` (del párpado al nervio). Pulsar una pieza o una parte del ojo hace scroll hasta su sitio.
- **Sin WebGL, con ahorro de datos o si el controlador gráfico falla:** aparece `eye.webp` y las piezas pasan a ser una lista. El motivo queda en `<html data-no3d>`. Con "reducir movimiento", nada se mueve solo, pero el ojo responde al puntero y al scroll.
- **Fondo (`pcb.js`):** dos canvas. Uno lleva las pistas, dibujadas una vez, y se desplaza a menor velocidad que el texto; en el otro caen los pulsos, que avanzan con el scroll y, si se admite movimiento, también solos. La semilla es fija. Las secciones son transparentes y el canvas del ojo se recorta a la suya.
- **Barras:** se rellenan con animación al entrar en pantalla.
- **Pie:** commit y fecha reales del build.

## 4. Infraestructura (`infra/main.tf`)

Terraform gestiona el proyecto de Cloudflare Pages `alejandro-diaz-benjumea` (que da el dominio `.pages.dev`). El estado se guarda en HCP Terraform, workspace `ominous-eye-cv`, en modo de ejecución **Local**: Terraform se ejecuta en GitHub Actions y HCP solo guarda y bloquea el estado. Cambiar el nombre del proyecto en Terraform sustituye el proyecto (borra el antiguo y crea el nuevo).

**Terraform vs HCP Terraform:** Terraform es la herramienta que compara el código con lo que existe en Cloudflare y aplica los cambios. HCP Terraform es el servicio que guarda el archivo de estado de forma remota, lo bloquea durante cada ejecución y conserva su historial.

## 5. CI/CD (`.github/workflows/deploy.yml`)

Se lanza con cualquier push (a `main` o a otra rama) o a mano (Actions → deploy → Run workflow):

1. **Checkout y Go.**
2. **Calidad:** `gofmt` (formato), `go vet` y `go test`. Si algo falla, se para y la web no cambia.
   **Seguridad:** `zizmor` revisa los workflows (inyecciones, permisos, acciones sin fijar) y `govulncheck` busca vulnerabilidades conocidas que afecten al generador. Las dos herramientas tienen la versión y los hashes fijados en `tools/ci`.
3. **Compilar:** `go run .` genera `dist/`.
4. **Comprobar credenciales:** si falta algún secreto, solo compila.
5. **Terraform init + fmt + validate.**
6. **Otras ramas:** `terraform plan` (muestra qué cambiaría, sin tocar nada). **main:** `terraform apply`.
7. **Wrangler** (CLI de Cloudflare) sube `dist/` al proyecto de Pages: a producción en `main` y, en cualquier otra rama, a una URL de vista previa propia (`<rama>.alejandro-diaz-benjumea.pages.dev`). No hace falta abrir un pull request.
8. **Redirección `www`:** en `main` se despliega también una rama `www` que solo contiene un `_redirects` con un 301 a la dirección principal, porque en `pages.dev` el prefijo `www.` se interpreta como nombre de rama.
9. **Limpieza (`cleanup.yml`, llamado como último job de `deploy.yml`):** tras cada despliegue, al borrar una rama o a mano, `tools/cleanup-deployments.sh` borra con la API de Cloudflare los despliegues que sobran: deja los 3 últimos de producción (para poder volver atrás), el último de `www` y el de cada rama que siga existiendo. Al borrar la rama de una prueba, su vista previa desaparece sola.

Versionado: los hitos se marcan cambiando `VERSION` en `main`; el workflow `tag` crea la etiqueta. Los cambios pequeños (una skill, un nivel, una frase) suben el último dígito (v3.2 → v3.2.1); los más grandes, el del medio (v3.2 → v3.3). Solo llevan versión los cambios en la web. Un push a `main` despliega si toca algo de la web o de su infraestructura. Si solo cambian las rutas excluidas por «Detect site changes» en `deploy.yml` (documentación, `VERSION`, `LICENSE`, `docs/`, `.gitignore`, Dependabot, los workflows `tag`/`cleanup` y ciertos ayudantes como `tools/ci/` o `tools/render-assets.js`), se ejecutan los tests pero no se despliega. `tools/machine/` y `tools/deploy/` sí activan el despliegue.

Configuración en GitHub (Settings → Secrets and variables → Actions):

| Tipo | Nombre | Para qué |
|---|---|---|
| Secreto | `CLOUDFLARE_API_TOKEN` | Token con permiso solo de Cloudflare Pages: Edit |
| Secreto | `TF_API_TOKEN` | Token de HCP Terraform para el estado |
| Variable | `CLOUDFLARE_ACCOUNT_ID` | ID de la cuenta de Cloudflare |
| Variable | `TF_CLOUD_ORGANIZATION` | Organización de HCP Terraform |

## 6. Seguridad

- Cabeceras: CSP sin `unsafe-inline` para scripts (hash calculado en el build), HSTS, `X-Frame-Options: DENY`, COOP/CORP, `Permissions-Policy` (sin cámara, micrófono, ubicación ni pagos), `nosniff`, `no-referrer`.
- Workflow: acciones fijadas por SHA, `GITHUB_TOKEN` de solo lectura, checkout sin credenciales persistidas y tiempo límite.
- Credenciales fuera del código, con permisos mínimos.
- Denegación de servicio: Cloudflare filtra los ataques DDoS en todos los planes y el tráfico estático no se cobra, así que un ataque no genera coste.

## 7. Dependabot

Servicio integrado de GitHub configurado en `.github/dependabot.yml`. Cada mes revisa si hay versiones nuevas de las acciones del workflow, del proveedor de Terraform, de Wrangler (`tools/deploy`) y de zizmor y govulncheck (`tools/ci`), con un `cooldown` de 7 días: no propone una versión hasta que lleva una semana publicada, para no coger una recién comprometida antes de que se detecte. Si las hay, abre un pull request con la actualización. Su rama ejecuta el workflow (formato, tests y compilación; GitHub no da los secretos a Dependabot, así que sin despliegue), así que se puede comprobar que todo sigue funcionando antes de fusionarlo. No fusiona nada por sí solo.
