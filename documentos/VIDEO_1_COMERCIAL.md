# Video 1 — Comercial (90 segundos, sin sonido)

Noventa segundos de ERP INFORMAL GLOBAL funcionando, para que alguien que no
lo conoce diga «me interesa». No enseña a usarlo: enseña qué problema resuelve.
El video se graba **sin audio**; la voz se monta después con el texto del
final.

---

## El prompt

Copia todo lo que hay dentro del recuadro y pásaselo a tu Claude de escritorio.

```
Vas a grabar un video comercial de 90 segundos de una aplicación web, usando
OBS Studio. Haces todo tú: levantar la aplicación, preparar OBS, grabar y
avisarme dónde quedó el archivo.

REGLAS QUE NO SE ROMPEN
1. No entres NUNCA a la dirección /_admin ni a nada que diga "Plataforma" o
   "Super Admin". Si por error llegas ahí, para la grabación y empieza de
   nuevo: esa pantalla no puede salir en el video.
2. El video es SOLO imagen. Ninguna fuente de audio, ningún micrófono, ninguna
   música.
3. No aparece ningún precio en ningún momento.
4. Muévete despacio. Antes de cada clic, lleva el cursor hasta el sitio y
   párate medio segundo. Un cursor a saltos se ve nervioso y resta
   credibilidad.
5. Respeta las esperas al segundo: después se le monta una voz encima y tiene
   que cuadrar.

PASO 1 — LEVANTAR LA APLICACIÓN
Abre una terminal y ejecuta, en este orden:

  cd C:\Users\JC\Desktop\ERP_INFORMAL_GLOBAL\ERP_INFORMAL-GLOBAL
  docker compose up -d
  docker compose restart web
  docker compose exec web python manage.py migrate
  docker compose exec web python manage.py seed_demo --reset
  cd frontend
  npm start

El `restart web` y el `--reset` no son opcionales: sin el primero el servidor
puede quedarse con código viejo y el membrete falla a mitad de la toma; sin el
segundo las cifras del video no son las que se esperan.

Espera a que http://localhost:4300 cargue y se vea el título
"ERP INFORMAL GLOBAL". No sigas sin eso.

PASO 2 — PREPARAR LA APLICACIÓN PARA LA TOMA
- Entra como co.admin / Andinas.Demo-2026.
- Ve a Membrete y sube un logo (cualquier PNG, mejor si parece el de una
  constructora). El plano más importante del video es un documento con ese
  logo: sin él, el video pierde la mitad de su fuerza.
- Cierra sesión y vuelve a http://localhost:4300/login.

PASO 3 — PREPARAR EL NAVEGADOR
- Ventana maximizada, zoom al 100 %, barra de marcadores oculta.
- Una sola pestaña abierta.
- Aplicación en español (el selector ES/EN, arriba a la derecha).
- Apaga las notificaciones del sistema: que no se cuele ningún aviso.

PASO 4 — ABRIR Y CONFIGURAR OBS STUDIO
- Abre OBS Studio.
- Crea una escena nueva y llámala "ERP comercial".
- Añádele una fuente de tipo "Captura de ventana" (Window Capture) y elige la
  ventana del navegador donde está la aplicación. NO uses captura de pantalla
  completa: así no se cuela nada de lo que haya fuera de la aplicación.
- Ajusta la fuente para que ocupe el lienzo entero, sin bordes negros.
- En Ajustes → Vídeo: resolución base y de salida 1920 x 1080, 30 fps.
- En Ajustes → Salida: formato de grabación MP4, calidad alta.
- En Ajustes → Audio: desactiva TODAS las fuentes (escritorio y micrófono).
  El video tiene que quedar sin pista de audio.
- En Ajustes → Atajos: F9 para empezar a grabar, F10 para parar.
- Comprueba en la vista previa que se ve la aplicación entera y nítida.

PASO 5 — GRABAR
Vuelve el foco al navegador, en http://localhost:4300/login.
Pulsa F9 y quédate 2 segundos quieto antes de la primera acción.
Después sigue esta tabla. La columna "quieto" es lo que hay que esperar
DESPUÉS de la acción, sin mover el ratón.

  0:00  /login       Nada. La pantalla de ingreso con el logo         8 s
  0:08  /login       Escribe co.admin, la contraseña, Ingresar        hasta cargar
  0:12  Inicio       Deja ver el tablero: trabajadores, nóminas       8 s
  0:20  Asistencia   Clic en el menú. La tabla de jornadas con horas  12 s
  0:32  Nómina       Clic en el menú. Abre el periodo 1 al 15 dic     6 s
  0:38  Periodo      Baja despacio por los 8 trabajadores. Clic en
                     "Ver cálculo" de uno                             14 s
  0:52  Periodo      Clic en "Desprendible" de Carlos Mejía. Abre el
                     PDF descargado A PANTALLA COMPLETA               14 s
  1:06  Finanzas     Vuelve al navegador. Clic en el menú. El costo
                     por obra                                         12 s
  1:18  /planes      Abre http://localhost:4300/planes. Baja hasta
                     ver Colombia (COP) y Estados Unidos (USD)        12 s
  1:30  —            Fin: 2 segundos quieto y F10

El plano del segundo 52 es el más importante del video: un documento con el
logo de la empresa, las partidas, el neto y la firma. Que se vea entero,
grande y quieto. Si sale mal, repite el video.

PASO 6 — COMPROBAR ANTES DE DÁRMELO
- Dura entre 85 y 95 segundos.
- No tiene pista de audio.
- /_admin no aparece en ningún fotograma, ni en la barra de direcciones.
- El PDF del desprendible lleva logo y se lee.
- No se ve ninguna notificación del sistema ni otra ventana.
- No aparece ningún precio.

Cuando termines, dime dónde quedó el archivo y cuánto dura. Si dura más de 95
segundos o menos de 85, dímelo: hay que repetirlo.
```

---

## Cómo montar el audio después

Graba la voz leyendo el texto del final **con el video delante**. Alinea el
segundo cero de los dos y comprueba tres puntos: que lo del código QR suene
mientras se ve Asistencia, que lo del desprendible empiece cuando aparece el
PDF, y que lo de los dos países suene con la página de planes en pantalla.

Si algo se desvía más de un segundo, **no muevas el video**: vuelve a grabar
esa frase un poco más rápida o más lenta. Es más fácil ajustar la voz.

---

## El texto para el audio

156 palabras. Leído con calma, a unas 145 palabras por minuto, cabe justo en
los 90 segundos. Léelo de corrido, con una pausa natural donde hay punto y
aparte.

---

En una obra, las horas se apuntan a mano. Y de ahí a la nómina, alguien pierde
el domingo con una calculadora.

ERP INFORMAL GLOBAL es asistencia y nómina para empresas de construcción.

El trabajador marca con un código QR en la obra: entrada, salida, hora y sitio.
Eso ya no se discute ni se apunta a mano.

La nómina se calcula sola con esas horas. Y no es una caja negra: cada pago se
abre y enseña de dónde sale, concepto por concepto.

Y cada trabajador recibe esto: su desprendible, con el logo, lo que cobra, lo
que se le descuenta y la firma. Para entregar en mano o llevar al banco.

Al cerrar la nómina, el costo llega solo a las finanzas de la obra. Siempre
sabes cuánto lleva gastado cada proyecto.

Liquidación informal por horas o nómina legal completa. Colombia en pesos,
Estados Unidos en dólares. Mira los planes y escríbenos.
