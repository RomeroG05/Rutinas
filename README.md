# Rutinas

Graba lo que haces en tu PC (clics, lo que escribes, atajos, desplazamientos) y repítelo con un clic: **1 vez, 2, las veces que quieras o sin fin**.

Por ejemplo: abrir el navegador, buscar en YouTube, poner música y cerrar el navegador.

Funciona en **Windows 10/11** y en **Linux basado en Debian** (Ubuntu, Linux Mint, Debian…). Las rutinas se adaptan a tus monitores, aunque cambie la resolución o el número de pantallas.

---

## Descargar e instalar

Descarga la última versión en **[Releases](https://github.com/RomeroG05/Rutinas-Repetici-n/releases/latest)**. Todo va incluido: **no necesitas instalar Python ni nada más**.

| Sistema | Archivo | Para qué |
|---|---|---|
| **Windows 10 / 11** | `Rutinas-Setup-X.Y.Z.exe` | Instalador (recomendado) |
| Windows | `Rutinas-X.Y.Z-windows-portable.zip` | Sin instalar, por ejemplo desde un USB |
| **Ubuntu, Linux Mint, Debian** | `rutinas_X.Y.Z_amd64.deb` | Instalador (recomendado) |
| Linux | `rutinas-X.Y.Z-linux-portable.tar.gz` | Sin instalar |

### Windows

1. Descarga **`Rutinas-Setup-X.Y.Z.exe`** y ábrelo.
2. Si aparece **«Windows protegió su PC»**, pulsa **Más información → Ejecutar de todas formas**. Sale porque el instalador no tiene firma digital de pago, no porque haya un problema.
3. Pulsa **Siguiente** hasta terminar. No pide contraseña de administrador: se instala solo para tu usuario.
4. Abre **Rutinas** desde el menú Inicio o el icono del escritorio. Se abre en tu navegador.

**Desinstalar:** Configuración → Aplicaciones → Rutinas → Desinstalar. Tus rutinas se conservan en `%LOCALAPPDATA%\Rutinas`; borra esa carpeta si no las quieres.

### Ubuntu, Linux Mint y Debian

1. Descarga **`rutinas_X.Y.Z_amd64.deb`**.
2. Haz doble clic en el archivo y pulsa **Instalar**, o, desde una terminal en la carpeta de descargas:
   ```bash
   sudo apt install ./rutinas_*_amd64.deb
   ```
3. Abre **Rutinas** desde el menú de aplicaciones.

**Desinstalar:** `sudo apt remove rutinas`. Tus rutinas se conservan en `~/.local/share/rutinas`.

> **Importante en Ubuntu:** Ubuntu usa *Wayland* por defecto, y Wayland no deja a ninguna aplicación grabar ni repetir clics en el escritorio. Cierra sesión y, en la pantalla de inicio, pulsa el engranaje (abajo a la derecha) y elige **«Ubuntu on Xorg»**. Linux Mint ya usa Xorg y funciona directamente. Si entras en Wayland, Rutinas te lo avisará.

### Abrir y cerrar

- Rutinas funciona en segundo plano y se maneja desde el navegador (`http://127.0.0.1:8765`). Solo es accesible desde tu propio PC.
- Si cierras la pestaña, Rutinas sigue abierta: al abrirla de nuevo desde el menú vuelve a aparecer la pestaña.
- Para cerrarla del todo, pulsa el botón **⏻ (Cerrar Rutinas)** arriba a la derecha.

### Alternativa: ejecutar desde el código

Si prefieres no usar el instalador, descarga el código (**Code → Download ZIP**) y:

- **Windows:** doble clic en `iniciar.bat`. Si no tienes Python, el archivo te ofrece instalarlo. `crear-acceso-directo.bat` pone un icono en el escritorio.
- **Linux:** `./iniciar.sh`. Si falta algún componente, lo instala con `apt`. `./crear-acceso-directo.sh` añade Rutinas al menú.

Así se guarda todo en la carpeta `data/` del proyecto.

---

## Uso

1. Pulsa **Grabar nueva rutina**, ponle un nombre y, si tienes varias pantallas, elige **en cuál grabar** (todas o solo una). Pulsa **Empezar a grabar**.
   También puedes pulsar **F8** desde cualquier programa para empezar sin abrir Rutinas.
2. Tienes 3 segundos para ir a la ventana donde empieza tu rutina. **Oirás un aviso** cuando empiece la grabación.
3. Haz lo que quieras repetir con normalidad.
4. Pulsa **F9** (desde cualquier programa) para terminar. Oirás otro aviso y la rutina se guarda sola.
5. En la rutina, elige las **repeticiones** (1 vez, 2 veces, otra cantidad o sin fin), la velocidad y la pantalla, y pulsa **Reproducir**.
6. Pulsa **F10** en cualquier momento para detener la reproducción.

### Atajos de teclado

Funcionan desde cualquier programa, aunque Rutinas esté minimizada:

| Acción | Por defecto |
|---|---|
| Empezar a grabar (sin abrir Rutinas) | **F8** |
| Terminar la grabación | **F9** |
| Detener la reproducción | **F10** |

En **Ajustes → Teclas de control** pulsa **Cambiar** y luego la tecla o combinación que quieras, por ejemplo `F7` o `Ctrl + Mayús + R`.

- Una tecla sola solo puede ser F1–F24, Pausa, Bloq Despl o Insert. Las letras y los números deben ir con Ctrl, Alt o Windows, para no confundirse con lo que escribes.
- La de empezar y la de terminar pueden ser la misma: así una misma tecla empieza y termina la grabación.
- El atajo de empezar se puede quitar con **Quitar**.
- Al grabar con el atajo, la rutina se llama «Rutina N» y usa la pantalla elegida la última vez. Puedes renombrarla después.

La cuenta atrás y los avisos sonoros también se cambian en **Ajustes**.

### Grabar juegos (tiempo exacto)

En la ventana de grabar, en «Qué vas a grabar», elige **Juegos (tiempo exacto)**. En este modo:

- Se guarda **cuánto tiempo mantienes cada tecla y cada botón** del ratón. Mantener W 4 segundos se repite como 4 segundos de W, aunque a la vez pulses Espacio o A.
- Se guarda el **movimiento de la cámara**, es decir, lo que mueves el ratón aunque el juego esconda o bloquee el cursor. En Windows se lee directamente del ratón (Raw Input) y se reproduce igual, con su misma velocidad.
- Todo se repite **en el mismo instante en que ocurrió**, con precisión de milisegundos.

En el rollo, cada tecla mantenida es una barra tan larga como el tiempo que estuvo pulsada. Lo que ocurre a la vez se dibuja en pistas paralelas. En la lista verás pasos como «Mantener W · mantenida 4,00 s» y «Soltar W».

Para que salga igual:

- Empieza la grabación y la reproducción **desde el mismo sitio y con la cámara mirando al mismo lado**.
- No cambies la sensibilidad del ratón en el juego entre grabar y reproducir.
- Si el juego se ejecuta como administrador, Rutinas también tiene que hacerlo; si no, Windows no deja grabar ni enviar teclas a ese juego.
- Algunos juegos online con sistemas antitrampas bloquean o castigan las pulsaciones simuladas. Usar macros puede ir contra sus normas: revísalas antes.

### Recortar el inicio o el final

Pulsa **Recortar** (tijeras) en la rutina. Mueve **Empieza en** y **Termina en**: en el rollo se ve sombreado lo que se va a quitar, y en la lista aparece tachado. Pulsa **Recortar** y después **Guardar cambios**. Si te equivocas, **Descartar** lo deshace antes de guardar.

Sirve, por ejemplo, para quitar el clic con el que cambiaste de ventana al empezar o los últimos segundos antes de pulsar F9.

### Grabar y repetir en una sola pantalla

- **Al grabar**, en «Grabar en» elige **Pantalla 1**, **Pantalla 2**…: solo se graban los clics, movimientos y desplazamientos de esa pantalla. Lo que escribas después de hacer clic en otra pantalla tampoco se graba, porque iría a una ventana de esa otra pantalla. Esa rutina se reproduce después solo en esa pantalla.
- **Al reproducir**, en «Pantalla» elige:
  - **Todas**: cada paso en la pantalla donde se grabó.
  - **Solo la pantalla N** y después:
    - **Omitir lo que pasó en otras pantallas**: se salta los pasos de las demás pantallas.
    - **Traer todo a esta pantalla**: hace todos los pasos en esa pantalla, aunque se grabaran en otra.

### Editar una rutina

Cada rutina se ve como un **rollo perforado**: cada paso es una perforación colocada en su momento. Debajo está la lista de pasos, donde puedes:

- Cambiar la espera antes de cada paso, reordenar pasos o borrarlos.
- Corregir el texto que se escribe.
- Añadir pasos a mano: **Esperar**, **Abrir página web**, **Abrir programa**, **Escribir texto**, **Pulsar tecla**, **Atajo de teclado**.

Truco: para rutinas a prueba de todo, usa «Abrir página web» y «Abrir programa» en vez de buscar iconos con el ratón, y maximiza las ventanas antes de hacer clic dentro de ellas.

También puedes **exportar** una rutina a un archivo e **importarla** en otro PC.

---

## Monitores: cómo se adaptan las rutinas

Cada clic se guarda con el monitor donde ocurrió y su posición dentro de él.

- **Mismas pantallas que al grabar:** el clic cae en el píxel exacto.
- **Otra resolución u otro número de monitores:** lo grabado en el monitor principal va al principal, y los demás se emparejan de izquierda a derecha. Si un monitor ya no existe, sus pasos pasan al principal.
- **Cerca de los bordes** (barra de direcciones, botón de cerrar, barra de tareas) se conserva la distancia al borde, teniendo en cuenta el escalado (125 %, 150 %…). **En el centro** se usa la proporción.
- En cada rutina puedes elegir otra forma de ajuste, o forzar que todo ocurra en un monitor concreto.

En Windows la app trabaja en píxeles físicos (es consciente del escalado por monitor), así que funciona con pantallas mixtas, por ejemplo una al 125 % y otra al 100 %.

---

## Para desarrolladores

**Arquitectura**

| Parte | Tecnología | Carpeta |
|---|---|---|
| Interfaz | React 19 + Vite + TypeScript | `frontend/` |
| API | Django (JSON sin dependencias extra) | `backend/routines/` |
| Motor | Python + `pynput` (captura y reproducción global), `screeninfo` | `backend/engine/` |
| Servidor | `waitress` + `whitenoise` sirviendo la interfaz compilada | `run.py` |

- La interfaz compilada vive en `backend/frontend_dist/` y **se incluye en el repositorio**, para que quien la use no necesite Node.js.
- Los datos (base SQLite y clave) se guardan en `data/`, que no se sube al repositorio.
- La API solo escucha en `127.0.0.1`. Las peticiones que modifican algo necesitan la cabecera `X-Rutinas: 1` y el mismo origen, para que ninguna web externa pueda lanzar rutinas.
- En Linux, `pynput` se instala sin `evdev` (que exige compilar). El modo X11 no lo necesita.

**Estructura del repositorio**

```
backend/            Django + motor de grabación/reproducción
  engine/           captura (pynput), compilador de pasos, reproductor, monitores
  routines/         modelos, API, estado del motor
  frontend_dist/    interfaz ya compilada (la sirve Django)
frontend/           código de la interfaz (React + Vite)
packaging/          instaladores
  rutinas.spec      PyInstaller: Python + app en una carpeta autónoma
  windows/          script de Inno Setup (Rutinas-Setup.exe)
  linux/            creación del paquete .deb y acceso del menú
.github/workflows/  compilación automática de los instaladores
run.py              punto de entrada (también del ejecutable)
iniciar.bat/.sh     arranque desde el código
```

**Desarrollo**

```bash
# Backend (puerto 8765)
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt pytest    # Windows
# .venv/bin/pip install ...                             # Linux
python run.py --no-browser

# Interfaz con recarga en caliente (puerto 5173, redirige /api al 8765)
cd frontend && npm install && npm run dev

# Compilar la interfaz para distribuirla (escribe en backend/frontend_dist)
npm run build

# Pruebas del motor
cd backend && ../.venv/Scripts/python -m pytest tests
```

Variables útiles: `RUTINAS_PORT`, `RUTINAS_DATA_DIR`, `RUTINAS_NO_BROWSER=1`, `RUTINAS_DEBUG=1`.

**Crear los instaladores**

La forma normal es automática. Sube el número de versión en `backend/rutinas_project/version.py` (y en `packaging/windows/version_info.txt`), haz commit y crea una etiqueta:

```bash
git tag v1.0.1 && git push origin v1.0.1
```

GitHub Actions (`.github/workflows/instaladores.yml`) compila la interfaz, pasa las pruebas, empaqueta con PyInstaller, comprueba que el ejecutable arranca, genera el `.exe` (Inno Setup) y el `.deb`, y lo publica todo en **Releases**. También se puede lanzar a mano desde *Actions → Instaladores → Run workflow*.

Para compilarlos en tu PC:

```bash
# Windows (necesita Inno Setup 6)
pip install pyinstaller
pyinstaller packaging/rutinas.spec --noconfirm --distpath build/dist --workpath build/work
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DAppVersion=1.0.0 packaging\windows\rutinas.iss
# → build/installer/Rutinas-Setup-1.0.0.exe

# Linux (Ubuntu 22.04 o más antiguo, para máxima compatibilidad)
pyinstaller packaging/rutinas.spec --noconfirm --distpath build/dist --workpath build/work
packaging/linux/build-deb.sh 1.0.0
# → build/installer/rutinas_1.0.0_amd64.deb
```

Instalada, la app guarda los datos en `%LOCALAPPDATA%\Rutinas` (Windows) o `~/.local/share/rutinas` (Linux).

**Formato de una rutina**

Una rutina es una lista de pasos (`move`, `click`, `drag`, `scroll`, `text`, `key`, `hotkey`, `wait`, `open_url`, `launch`). Cada paso lleva `delay` (los segundos que espera antes de ejecutarse). Las posiciones del ratón se guardan como `{x, y, m, rx, ry}`: coordenada absoluta, índice del monitor y posición relativa dentro de él. Consulta `backend/engine/compiler.py`.
