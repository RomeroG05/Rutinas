<p align="center">
  <img src="assets/rutinas.png" alt="" width="96" height="96">
</p>

<h1 align="center">Rutinas</h1>

<p align="center">
  Graba lo que haces en tu PC y repítelo con un clic: <strong>1 vez, 2, las veces que quieras o sin fin</strong>.<br>
  Para Windows 10/11, Ubuntu, Linux Mint y Debian. Sin saber programar.
</p>

<p align="center">
  <a href="https://github.com/RomeroG05/Rutinas/releases/latest"><strong>⬇ Descargar la última versión</strong></a>
  ·
  <a href="#cómo-se-usa">Cómo se usa</a>
  ·
  <a href="#iniciar-rutinas-en-cada-sistema">Iniciar en cada sistema</a>
  ·
  <a href="#tecnologías">Tecnologías</a>
</p>

![Pantalla principal de Rutinas: tarjetas de rutinas arriba y, debajo, la rutina «Música de la tarde» dibujada como un rollo perforado con carriles de ratón, teclado y sistema](docs/capturas/01-inicio.png)

---

## Qué es

Rutinas aprende de ti: pulsas **Grabar**, haces la tarea una vez y la app la convierte en pasos que puede repetir sola. Por ejemplo:

- Abrir el navegador, buscar en YouTube, poner música y cerrarlo.
- Rellenar cada mañana el mismo formulario o abrir los mismos programas.
- Repetir una acción en un juego manteniendo teclas y moviendo la cámara.

Cada rutina se ve como un **rollo de pianola**: cada clic, texto o atajo es una perforación colocada en su momento. Se entiende de un vistazo qué hace y cuánto dura.

## Qué tiene

| | |
|---|---|
| **Grabar y repetir** | Clics, arrastres, desplazamientos, lo que escribes y los atajos de teclado. Repite 1 vez, 2, N veces o **sin fin**, a 0,5×–3× de velocidad y con pausa entre vueltas. |
| **Modo juegos** | Guarda cuánto mantienes cada tecla y el movimiento de la cámara, al milisegundo. |
| **Atajos globales** | **F8** empieza a grabar, **F9** termina y **F10** detiene. Funcionan desde cualquier programa y se pueden cambiar por otras teclas o combinaciones. |
| **Avisos sonoros** | Un sonido al empezar y otro al terminar de grabar, para saberlo sin mirar. |
| **Varios monitores** | Las rutinas se adaptan si cambia la resolución, el escalado o el número de pantallas. Puedes grabar o reproducir en una sola pantalla. |
| **Vídeo de la grabación** | Mientras grabas se guarda un vídeo ligero de la pantalla. En el editor lo ves junto a los pasos, al milisegundo, con el cursor y las teclas pulsadas encima. |
| **Cámara como al empezar** | En juegos, antes de cada vuelta la cámara gira hasta quedar igual que al empezar la grabación. En tu PC, sin IA y en menos de un segundo. |
| **Volver al inicio con IA** | Opcional: si el personaje acaba en otro sitio, Claude o Gemini (conectados con tu cuenta) lo llevan de vuelta al punto de inicio. |
| **Editor** | Recorta el inicio o el final, cambia esperas, reordena, corrige textos y añade pasos a mano (abrir web, abrir programa, esperar…). |
| **Historial** | Cada reproducción queda anotada: cuándo, cuánto duró, cuántas vueltas dio y cómo terminó. |
| **Exportar e importar** | Pasa una rutina a otro PC en un archivo. |
| **Buscar actualizaciones** | Un botón en Ajustes comprueba si hay una versión nueva en GitHub y la instala si quieres. |
| **Privado** | Todo funciona en tu PC; no se envía nada a internet. Solo hay dos excepciones: «Volver al inicio con IA», si la activas, envía dos capturas del monitor del juego al motor que elijas; y «Buscar actualizaciones», al pulsarlo, consulta GitHub sin enviar nada tuyo. |

---

## Instalar

Descarga la última versión en **[Releases](https://github.com/RomeroG05/Rutinas/releases/latest)**. Todo va incluido: **no necesitas instalar Python ni nada más**.

| Sistema | Archivo | Para qué |
|---|---|---|
| **Windows 10 / 11** | `Rutinas-Setup-X.Y.Z.exe` | Instalador (recomendado) |
| Windows | `Rutinas-X.Y.Z-windows-portable.zip` | Sin instalar, por ejemplo desde un USB |
| **Ubuntu, Linux Mint, Debian** | `rutinas_X.Y.Z_amd64.deb` | Instalador (recomendado) |
| Linux | `rutinas-X.Y.Z-linux-portable.tar.gz` | Sin instalar |

**Requisitos:** Windows 10 u 11 de 64 bits, o Ubuntu 22.04+, Linux Mint 21+ o Debian 12+ de 64 bits con sesión **Xorg**. Unos 70 MB de espacio y cualquier navegador moderno.

---

## Iniciar Rutinas en cada sistema

Rutinas funciona en segundo plano y se maneja desde una pestaña del navegador (`http://127.0.0.1:8765`), que se abre sola. Solo es accesible desde tu propio PC.

### Windows 10 y 11

1. Descarga **`Rutinas-Setup-X.Y.Z.exe`** y ábrelo.
2. Si aparece **«Windows protegió su PC»**, pulsa **Más información → Ejecutar de todas formas**. Sale porque el instalador no tiene firma digital de pago, no porque haya un problema.
3. Pulsa **Siguiente** hasta terminar. No pide contraseña de administrador: se instala solo para tu usuario.
4. **Para iniciarla:** menú Inicio → **Rutinas**, o el icono del escritorio.

*Versión portable:* descomprime el `.zip` donde quieras y abre **`Rutinas.exe`**.

**Desinstalar:** Configuración → Aplicaciones → Rutinas → Desinstalar. Tus rutinas se conservan en `%LOCALAPPDATA%\Rutinas`; borra esa carpeta si no las quieres.

### Ubuntu

1. Descarga **`rutinas_X.Y.Z_amd64.deb`**, haz doble clic y pulsa **Instalar**, o en una terminal:
   ```bash
   sudo apt install ./rutinas_*_amd64.deb
   ```
2. **Cambia a Xorg (solo la primera vez).** Ubuntu usa *Wayland* por defecto, y Wayland no deja a ninguna aplicación grabar ni repetir clics. Cierra sesión, pulsa tu usuario y, antes de escribir la contraseña, el **engranaje** de abajo a la derecha → **«Ubuntu on Xorg»** (en español puede aparecer como «Ubuntu sobre Xorg»). Ubuntu lo recuerda para las siguientes veces. Si entras en Wayland, Rutinas te lo avisará.
3. **Para iniciarla:** botón **Mostrar aplicaciones** → **Rutinas**, o `rutinas` en una terminal.

### Linux Mint

1. Haz doble clic en **`rutinas_X.Y.Z_amd64.deb`** y pulsa **Instalar paquete** (o usa el mismo comando `apt` de Ubuntu).
2. Linux Mint (Cinnamon, MATE y Xfce) ya usa Xorg: no tienes que cambiar nada.
3. **Para iniciarla:** menú → **Accesorios** → **Rutinas**, o `rutinas` en una terminal.

> **Teclas y cámara en juegos (uinput).** El paquete `.deb` crea un teclado y un ratón virtuales que los juegos ven como reales, y da permiso al usuario de la sesión sin `sudo`. Si usas la versión portable o el código, actívalo una vez y vuelve a iniciar sesión:
> ```bash
> echo 'KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess", OPTIONS+="static_node=uinput"' | sudo tee /etc/udev/rules.d/60-rutinas-uinput.rules
> echo uinput | sudo tee /etc/modules-load.d/rutinas-uinput.conf
> sudo modprobe uinput
> sudo udevadm control --reload-rules && sudo udevadm trigger
> ```
> **Ajustes → Este equipo** muestra qué método se usa: «uinput» es el bueno; «XTest» funciona, pero algunos juegos lo ignoran.

### Debian

1. Instala el paquete desde una terminal:
   ```bash
   sudo apt install ./rutinas_*_amd64.deb
   ```
2. Debian con GNOME usa Wayland por defecto: en la pantalla de inicio, pulsa el engranaje y elige **«GNOME on Xorg»** («GNOME sobre Xorg»). Con Xfce, KDE en X11, MATE o Cinnamon no hace falta.
3. **Para iniciarla:** menú de aplicaciones → **Rutinas**, o `rutinas` en una terminal.

*Linux portable (cualquier distribución):* `tar xzf rutinas-X.Y.Z-linux-portable.tar.gz` y después `./Rutinas/rutinas`.

**Desinstalar en Linux:** `sudo apt remove rutinas`. Tus rutinas se conservan en `~/.local/share/rutinas`.

### Abrir y cerrar

- Si cierras la pestaña, Rutinas sigue funcionando (los atajos F8, F9 y F10 también). Ábrela de nuevo desde el menú y vuelve a aparecer.
- Para cerrarla del todo, pulsa **⏻ (Cerrar Rutinas)** arriba a la derecha.

### Alternativa: ejecutar desde el código

Si prefieres no usar el instalador, descarga el código (**Code → Download ZIP**) y:

- **Windows:** doble clic en `iniciar.bat`. Si no tienes Python, el archivo te ofrece instalarlo. `crear-acceso-directo.bat` pone un icono en el escritorio.
- **Linux:** `./iniciar.sh`. Si falta algún componente, lo instala con `apt`. `./crear-acceso-directo.sh` añade Rutinas al menú.

Así se guarda todo en la carpeta `data/` del proyecto.

---

## Cómo se usa

### 1. Grabar

Pulsa **Grabar nueva rutina** (o **F8** desde cualquier programa). Ponle un nombre, elige qué vas a grabar y, si tienes varias pantallas, en cuál.

![Ventana «Grabar una rutina nueva» con el nombre, la elección entre «Programas y webs» y «Juegos (tiempo exacto)», la pantalla donde grabar y los tres pasos que explican cómo grabar](docs/capturas/03-grabar.png)

Tienes 3 segundos para ir a la ventana donde empieza tu rutina. **Oirás un aviso** y empezará la grabación. Haz la tarea con normalidad; puedes minimizar Rutinas. Mientras tanto ves el tiempo y las acciones captadas:

![Ventana «Grabando» con el contador de tiempo, las acciones captadas y los botones Descartar y Terminar y guardar](docs/capturas/04-grabando.png)

Pulsa **F9** para terminar. Oirás otro aviso y la rutina se guardará sola.

### 2. Revisar y reproducir

Cada rutina tiene su **rollo**, con tres carriles: ratón, teclado y sistema (esperas y abrir webs o programas). Debajo está la lista de pasos y, a la derecha, cómo se reproduce:

![Rutina «Música de la tarde»: rollo con los pasos en su momento, lista de pasos (abrir página web, esperar, clic, escribir texto…) y panel «Cómo se reproduce»](docs/capturas/02-rutina.png)

Elige las **repeticiones** (1 vez, 2 veces, otra cantidad o **sin fin**), la pausa entre vueltas y la velocidad, y pulsa **Reproducir**. Una barra arriba indica la vuelta y el paso, y una línea roja recorre el rollo. **F10** la detiene al instante, también en las repeticiones sin fin.

![Reproduciendo «Descanso cada media hora»: barra superior con la vuelta 1 de 3 y el botón Detener, y la línea roja avanzando por el rollo](docs/capturas/12-reproduciendo.png)

### 3. Editar

En la lista de pasos puedes:

- Cambiar la espera antes de cada paso, reordenar pasos o borrarlos.
- Corregir el texto que se escribe.
- Añadir pasos a mano con **Añadir paso**: **Esperar**, **Abrir página web**, **Abrir programa**, **Escribir texto**, **Pulsar tecla**, **Atajo de teclado**.
- **Mostrar movimientos** enseña también los movimientos del ratón entre clic y clic.

Los cambios se aplican al pulsar **Guardar cambios**; **Descartar** los deshace.

Truco: para rutinas a prueba de todo, usa «Abrir página web» y «Abrir programa» en vez de buscar iconos con el ratón, y maximiza las ventanas antes de hacer clic dentro de ellas.

Para cambiar el nombre, pulsa sobre el título de la rutina y escribe. En el menú **⋯** puedes duplicarla, **exportarla** a un archivo o eliminarla. Con **Importar** (en *Mis rutinas*) la cargas en otro PC.

### Recortar el inicio o el final

Pulsa **Recortar** (tijeras). Mueve **Empieza en** y **Termina en**: en el rollo se sombrea lo que se va a quitar, y en la lista aparece tachado. Pulsa **Recortar** y después **Guardar cambios**.

![Panel «Recortar la rutina» con los deslizadores Empieza en y Termina en; el rollo sombrea el principio y el final que se quitarán](docs/capturas/05-recortar.png)

Sirve, por ejemplo, para quitar el clic con el que cambiaste de ventana al empezar o los últimos segundos antes de pulsar F9.

**Con vídeo**, el recorte se ve sobre la grabación: al mover **Empieza en** o **Termina en**, el vídeo salta justo al punto del corte. Lo que se quita aparece rayado, en la imagen y en la barra de tiempo.

- **Ver cómo queda** reproduce solo la parte que se conserva, de principio a fin.
- **Ver el inicio que se quita** y **Ver el final que se quita** enseñan los segundos que vas a quitar, para comprobar que no sobra ni falta nada.

![Recorte con vídeo: arriba los deslizadores; debajo el vídeo con «Se conserva de 00:01.613 a 00:03.401», los botones Ver cómo queda, Ver el inicio que se quita y Ver el final que se quita, la imagen rayada con el aviso «Esta parte se quita» y la barra de tiempo con los dos extremos rayados](docs/capturas/16-recortar-video.png)

### Grabar juegos (tiempo exacto)

Al grabar, en «Qué vas a grabar», elige **Juegos (tiempo exacto)**. En este modo:

- Se guarda **cuánto tiempo mantienes cada tecla y cada botón** del ratón. Mantener W 4 segundos se repite como 4 segundos de W, aunque a la vez pulses Espacio o A.
- Se guarda el **movimiento de la cámara**, es decir, lo que mueves el ratón aunque el juego esconda o bloquee el cursor. En Windows se lee directamente del ratón (Raw Input) y se reproduce con la misma velocidad.
- Todo se repite **en el mismo instante en que ocurrió**, con precisión de milisegundos.

En el rollo, cada tecla mantenida es una barra tan larga como el tiempo que estuvo pulsada, y lo que ocurre a la vez va en pistas paralelas. Aquí, W se mantiene 4 s mientras se salta, se gira a la izquierda (A), se dispara y la cámara gira:

![Rutina de juego: en el carril de teclado una barra larga de W mantenida y debajo Espacio y A; en el de ratón, los tramos de cámara y el botón izquierdo mantenido. La lista muestra «Mantener W · Mantenida 4,00 s», «Soltar Espacio»…](docs/capturas/06-juegos.png)

Para que salga igual:

- Empieza la grabación y la reproducción **desde el mismo sitio y con la cámara mirando al mismo lado**.
- No cambies la sensibilidad del ratón en el juego entre grabar y reproducir.
- Si el juego se ejecuta como administrador, Rutinas también tiene que hacerlo; si no, Windows no deja grabar ni enviar teclas a ese juego.
- Algunos juegos online con sistemas antitrampas bloquean o castigan las pulsaciones simuladas. Usar macros puede ir contra sus normas: revísalas antes.
- En Linux, la cámara se graba del ratón físico (XInput2 Raw), así que funciona aunque el juego bloquee el cursor en el centro.

### Ver el vídeo de la grabación

Al abrir una rutina grabada aparece **Vídeo de la grabación**, encima de la lista de pasos. Solo enseña lo que se grabó: **no mueve tu ratón ni pulsa teclas**.

![Vídeo de una grabación de juego en el editor: la imagen con el cursor marcado, las teclas W y Espacio pulsadas, el tiempo 00:01.621 y debajo la barra de tiempo con un punto por paso y los datos del paso: cursor, teclas y duración](docs/capturas/13-video.png)

- **Elige un paso** en el rollo o en la lista y el vídeo salta a ese instante. Al revés, **mueve el vídeo** y se resalta el paso que ocurría.
- Arriba a la derecha está el tiempo exacto (`MM:SS.mmm` y en milisegundos). Abajo a la izquierda, las teclas y botones que estaban pulsados.
- Debajo: posición del cursor (en píxeles y en % de la pantalla), qué había pulsado y cuánto duró el paso.
- Teclado: **Espacio** reproduce o pausa, **← →** avanzan imagen a imagen (**Mayús** para saltar 1 s), **,** y **.** van al paso anterior o siguiente.
- La calidad se elige en **Ajustes → Vídeo de las grabaciones**: baja (unos 8 MB por minuto), media (25 MB, la predeterminada), alta (80 MB) o sin vídeo. Desde ahí también se borran todos los vídeos; las rutinas no cambian.

### Cámara como al empezar en cada vuelta

Para repetir una rutina de juego, el personaje tiene que empezar mirando al mismo lado. Al grabar, Rutinas guarda una captura de ese **punto de inicio**. En las rutinas de juego viene activado **Cámara como al empezar en cada vuelta**: antes de cada vuelta, Rutinas mide cuánto se ha girado la imagen respecto a esa captura y gira exactamente lo que falta, en tu PC, sin IA y en menos de un segundo.

- Aunque el personaje haya quedado algo más adelante o más atrás, la cámara se alinea bien: Rutinas compara la escena a varias distancias.
- Si la vista ha cambiado tanto que no se puede reconocer, no gira a ciegas: deja la cámara como estaba y te avisa al terminar.

<img src="docs/capturas/14-ia-inicio.png" alt="Opciones de una rutina de juego: interruptores «Cámara como al empezar en cada vuelta» y «Volver también al mismo sitio con IA», miniatura del punto de inicio, selector Claude Code o Gemini e interruptor «Antes de cada vuelta»" width="372">

### Volver al punto de inicio con IA (opcional)

Si además el personaje acaba en otro sitio, activa **Volver también al mismo sitio con IA**:

1. **Cámara, en tu PC y sin IA** (menos de 1 s), como en el apartado anterior. Si la escena ya coincide, no se llama a la IA.
2. **IA, solo si el personaje está en otro sitio**: Claude o Gemini mira las dos capturas y camina hasta el punto de inicio. Después de cada movimiento, la comprobación vuelve a ser local, sin gastar otra consulta.


1. En **Ajustes → Volver al inicio con IA**, conecta al menos un servicio con tu cuenta, sin claves. Cada uno se conecta a través de su aplicación:
   - **Claude**, con la aplicación [Claude Code](https://claude.com/claude-code).
   - **Gemini**, con la aplicación [Antigravity](https://antigravity.google) de Google.

   Si no tienes la aplicación, **Descargar** te lleva a su página. Con la aplicación instalada, pulsa **Conectar**: se abre una ventana, inicias sesión en el navegador y Rutinas lo detecta solo. Si ya habías iniciado sesión en la aplicación, aparece directamente como **Conectado**. Rutinas no ve ni guarda tu contraseña: la sesión la guarda la propia aplicación.
2. Pulsa **Probar conexión**. Puedes elegir el modelo: uno rápido tarda menos en cada intento y uno preciso acierta más.
3. En la rutina, activa **Volver también al mismo sitio con IA**, elige el motor y si quieres hacerlo **antes de cada vuelta** o solo antes de la primera.

![Ajustes de IA: Claude (con Claude Code) y Gemini (con Antigravity) conectados, con Probar conexión, el modelo y la opción de usar una clave de API; debajo, intentos y tiempo máximo; a la derecha, los ajustes del vídeo](docs/capturas/15-ajustes-ia.png)

Si prefieres pagar por uso, en **Usar una clave de API en su lugar** puedes guardar una clave de Anthropic o de Gemini. Se guarda cifrada con tu usuario de Windows, o en Linux en el llavero del sistema (si no hay, en un archivo que solo tu usuario puede leer), y no se vuelve a mostrar.

A tener en cuenta:

- Lo normal es que tarde **menos de un segundo**, sin usar la IA. Cada consulta a la IA tarda unos 2 s con Claude (la sesión se prepara al empezar la reproducción) y entre 10 y 15 s con Gemini, y gasta un poco del uso incluido en tu cuenta.
- La primera vez, Rutinas da un pequeño giro de prueba para medir la sensibilidad de la cámara y la recuerda para las siguientes. Se para al coincidir o al llegar a los **intentos** o el **tiempo máximo** de Ajustes. Si no lo consigue, la rutina se reproduce igual y te avisa al terminar.
- La IA solo puede usar las teclas de movimiento y las que ya usa la rutina, con pulsaciones cortas; nunca Escape, Windows ni atajos del sistema. **F10** la detiene en cualquier momento.
- Funciona mejor con sitios fáciles de reconocer. En escenas muy parecidas o con mucho movimiento puede no acertar.
- Lo mismo que con cualquier macro: revisa las normas del juego antes de usarlo en partidas online.

### Grabar y repetir en una sola pantalla

- **Al grabar**, en «Grabar en» elige **Pantalla 1**, **Pantalla 2**…: solo se graban los clics, movimientos y desplazamientos de esa pantalla. Lo que escribas después de hacer clic en otra pantalla tampoco se graba. Esa rutina se reproduce después solo en esa pantalla.
- **Al reproducir**, en «Pantalla» elige:
  - **Todas**: cada paso en la pantalla donde se grabó.
  - **Solo la pantalla N** y después:
    - **Omitir lo que pasó en otras pantallas**: se salta los pasos de las demás pantallas.
    - **Traer todo a esta pantalla**: hace todos los pasos en esa pantalla, aunque se grabaran en otra.

![Panel «Cómo se reproduce» con «Solo la pantalla 2» elegido y las opciones Omitir lo que pasó en otras pantallas y Traer todo a esta pantalla](docs/capturas/07-opciones.png)

La sección **Pantallas** muestra tus monitores tal como los ve Rutinas, con su resolución y escalado:

![Sección Pantallas: dibujo de los dos monitores conectados con su resolución, escala y posición, y explicación de cómo se adaptan las rutinas](docs/capturas/08-pantallas.png)

### Atajos de teclado

Funcionan desde cualquier programa, aunque Rutinas esté minimizada:

| Acción | Por defecto |
|---|---|
| Empezar a grabar (sin abrir Rutinas) | **F8** |
| Terminar la grabación | **F9** |
| Detener la reproducción | **F10** |

En **Ajustes → Teclas de control** pulsa **Cambiar** y después la tecla o combinación que quieras, por ejemplo `F7` o `Ctrl + Mayús + R`.

![Ajustes: teclas de control F8, F9 y F10 con el botón Cambiar, cuenta atrás de 3 segundos, sonido al grabar y datos de este equipo](docs/capturas/09-ajustes.png)

- Una tecla sola solo puede ser F1–F24, Pausa, Bloq Despl o Insert. Las letras y los números deben ir con Ctrl, Alt o Windows, para no confundirse con lo que escribes.
- La de empezar y la de terminar pueden ser la misma: así una tecla empieza y termina la grabación.
- El atajo de empezar se puede quitar con **Quitar**.
- Al grabar con el atajo, la rutina se llama «Rutina N» y usa la pantalla y el modo elegidos la última vez. Puedes renombrarla después.

La cuenta atrás y los avisos sonoros también se cambian en **Ajustes**.

### Buscar actualizaciones

En **Ajustes → Este equipo**, pulsa **Buscar actualizaciones**. Rutinas consulta GitHub y te dice si hay algo nuevo:

- **Instalada en Windows o con el .deb:** muestra la versión nueva y **Actualizar ahora** descarga el instalador de GitHub, comprueba su huella SHA-256, lo instala y vuelve a abrir Rutinas. En Linux, el sistema pide tu contraseña en su propia ventana.
- **Desde el código (git):** muestra los cambios nuevos de la rama `main` y **Actualizar ahora** hace `git pull --ff-only`, instala las dependencias si cambiaron y reinicia. Si tienes cambios propios sin guardar, no los toca y te lo dice.
- **Versión portable:** te lleva a la página de descarga.

<img src="docs/capturas/17-actualizaciones.png" alt="Ajustes, Este equipo: Rutinas 1.1.0 instalada en Windows, botón Buscar actualizaciones y aviso «Hay una versión nueva: Rutinas 1.2.0» con Actualizar ahora y Ver en GitHub" width="566">

Nada se instala sin que lo confirmes, y no se puede actualizar mientras se graba o se reproduce una rutina.

### Historial

**Historial** guarda las últimas 100 reproducciones: cuándo empezaron, cuánto duraron, cuántas vueltas dieron y si terminaron bien, se detuvieron o fallaron.

![Historial con las últimas reproducciones: rutina, inicio, duración, vueltas y estado](docs/capturas/10-historial.png)

### En pantallas pequeñas

La interfaz se adapta a ventanas estrechas, por ejemplo si dejas Rutinas en media pantalla mientras trabajas.

<img src="docs/capturas/11-movil.png" alt="Rutinas en una ventana estrecha: la rutina, su rollo y sus pasos en una sola columna" width="300">

---

## Monitores: cómo se adaptan las rutinas

Cada clic se guarda con el monitor donde ocurrió y su posición dentro de él.

- **Mismas pantallas que al grabar:** el clic cae en el píxel exacto.
- **Otra resolución u otro número de monitores:** lo grabado en el monitor principal va al principal, y los demás se emparejan de izquierda a derecha. Si un monitor ya no existe, sus pasos pasan al principal.
- **Cerca de los bordes** (barra de direcciones, botón de cerrar, barra de tareas) se conserva la distancia al borde, teniendo en cuenta el escalado (125 %, 150 %…). **En el centro** se usa la proporción.
- En cada rutina puedes elegir otra forma de ajuste, o forzar que todo ocurra en un monitor concreto.

En Windows la app trabaja en píxeles físicos (es consciente del escalado por monitor), así que funciona con pantallas mixtas, por ejemplo una al 125 % y otra al 100 %.

---

## Tecnologías

| Parte | Tecnología | Para qué |
|---|---|---|
| Interfaz | **React 19**, **TypeScript**, **Vite 7**, iconos **lucide-react**, tipografía Libre Franklin | La aplicación que ves en el navegador |
| Servidor y API | **Python 3.10+**, **Django 5.2 / 6** (API JSON propia, sin frameworks extra), **SQLite** | Guarda rutinas, ajustes e historial |
| Servidor web | **waitress** + **whitenoise** | Sirve la interfaz y la API solo en `127.0.0.1` |
| Motor | **pynput** (captura y reproducción global de ratón y teclado), **screeninfo** (monitores) | Grabar y repetir en Windows y X11 |
| Modo juegos | **Raw Input** y **SendInput** de Win32 (vía `ctypes`); en Linux **uinput** (con **XTest** de reserva) y **XInput2 Raw**; temporizador de 1 ms | Teclas mantenidas y cámara con tiempo exacto |
| Vídeo | **mss** (captura) y **Pillow** (JPEG), en dos hilos | Vídeo ligero sincronizado con los pasos |
| Visión local | **numpy** (correlación de fase con FFT) | Alinear la cámara en menos de 1 s, sin IA |
| IA (opcional) | **Claude Code** (`claude -p`) y **Antigravity** (`agy -p`) sin interfaz, con salida JSON validada; la API de **Gemini** como alternativa | Volver al punto de inicio antes de repetir |
| Empaquetado | **PyInstaller**, **Inno Setup** (`.exe`), `dpkg-deb` (`.deb`) | Instaladores sin dependencias |
| Automatización | **GitHub Actions** | Prueba, compila y publica los instaladores en Releases |
| Pruebas | **pytest** (con `xvfb` en Linux) | Compilador de pasos, reproductor, atajos, monitores |

### Cómo funciona por dentro

1. **Grabar:** el motor escucha el ratón y el teclado de todo el sistema y guarda cada acción con su instante y el monitor donde ocurrió.
2. **Compilar:** esos eventos se convierten en pasos legibles: los clics y movimientos se agrupan, las letras seguidas se vuelven «Escribir texto» y las combinaciones, «Atajo de teclado». En modo juegos se conservan las pulsaciones y sueltas tal cual, con la cámara en tramos de 8 ms.
3. **Reproducir:** el reproductor recorre los pasos con un horario fijo, ajusta cada posición a los monitores actuales y se puede detener en cualquier momento con F10.
4. **Vídeo:** un hilo captura la pantalla a ritmo fijo y otro la comprime en JPEG; cada imagen guarda el mismo reloj que los pasos, la posición del cursor y lo que estaba pulsado. Todo va a un único archivo, con un límite de 1,5 GB y 1 hora.
5. **Volver al inicio:** primero, en local, la **correlación de fase** (FFT con numpy) mide el giro de la imagen respecto al punto de inicio con precisión de décimas de píxel, en unos 10 ms. Si la confianza de la medida (pico frente al ruido) es baja, prueba varias escalas, porque el personaje puede estar algo más cerca o más lejos; si sigue sin estar clara, no gira. Las partes que no cambian nunca durante la grabación, como el HUD, se descartan usando el propio vídeo. Con una calibración de cuentas por píxel, que se mide sola y se recuerda, gira exactamente lo que falta. Solo si la escena sigue sin parecerse, la IA (Claude Code en una sesión abierta o Antigravity) mira las dos capturas y responde con pocas acciones de movimiento, que Rutinas comprueba y limita antes de hacerlas.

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
