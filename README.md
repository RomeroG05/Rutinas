# Rutinas

Graba lo que haces en tu PC (clics, lo que escribes, atajos, desplazamientos) y repítelo con un clic: **1 vez, 2, las veces que quieras o sin fin**.

Por ejemplo: abrir el navegador, buscar en YouTube, poner música y cerrar el navegador.

Funciona en **Windows 10/11** y en **Linux basado en Debian** (Ubuntu, Linux Mint, Debian…). Las rutinas se adaptan a tus monitores, aunque cambie la resolución o el número de pantallas.

---

## Cómo empezar

### Windows

1. Descarga el proyecto: botón verde **Code → Download ZIP** y descomprímelo (o `git clone`).
2. Haz doble clic en **`iniciar.bat`**.
   - Si no tienes Python, el propio archivo te ofrece instalarlo. Después vuelve a abrir `iniciar.bat`.
   - La primera vez tarda un par de minutos porque instala lo necesario.
3. Se abrirá tu navegador en `http://127.0.0.1:8765`. **No cierres la ventana negra** mientras uses Rutinas.
4. Opcional: doble clic en **`crear-acceso-directo.bat`** para tener «Rutinas» en el escritorio.

### Ubuntu, Linux Mint y Debian

1. Descarga y descomprime el proyecto (o `git clone`).
2. Abre una terminal en la carpeta y ejecuta:
   ```bash
   ./iniciar.sh
   ```
   Si falta algún componente de Python, el script lo instala con `apt` y te pedirá tu contraseña una sola vez.
3. Opcional: ejecuta `./crear-acceso-directo.sh` para añadir «Rutinas» al menú de aplicaciones y al escritorio.

> **Importante en Ubuntu:** Ubuntu usa *Wayland* por defecto, y Wayland no deja a ninguna aplicación grabar ni repetir clics en el escritorio. Cierra sesión y, en la pantalla de inicio, pulsa el engranaje (abajo a la derecha) y elige **«Ubuntu on Xorg»**. Linux Mint ya usa Xorg y funciona directamente. Si entras en Wayland, Rutinas te lo avisará.

---

## Uso

1. Pulsa **Grabar nueva rutina**, ponle un nombre y pulsa **Empezar a grabar**.
2. Tienes 3 segundos para ir a la ventana donde empieza tu rutina.
3. Haz lo que quieras repetir con normalidad.
4. Pulsa **F9** (desde cualquier programa) para terminar. La rutina se guarda sola.
5. En la rutina, elige las **repeticiones** (1 vez, 2 veces, otra cantidad o sin fin), la velocidad y la pantalla, y pulsa **Reproducir**.
6. Pulsa **F10** en cualquier momento para detener la reproducción.

Las teclas F9/F10 y la cuenta atrás se pueden cambiar en **Ajustes**.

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

**Formato de una rutina**

Una rutina es una lista de pasos (`move`, `click`, `drag`, `scroll`, `text`, `key`, `hotkey`, `wait`, `open_url`, `launch`). Cada paso lleva `delay` (los segundos que espera antes de ejecutarse). Las posiciones del ratón se guardan como `{x, y, m, rx, ry}`: coordenada absoluta, índice del monitor y posición relativa dentro de él. Consulta `backend/engine/compiler.py`.
