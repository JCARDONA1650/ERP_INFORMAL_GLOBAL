# Video 1 — Comercial (90 segundos, sin sonido)

**Qué es:** un video de **90 segundos** que graba la pantalla de ERP INFORMAL
GLOBAL funcionando en local. **Sin audio**: el sonido se añade después, con el
guion de la sección 5.

**Para qué:** que alguien que no conoce la aplicación la vea noventa segundos y
diga «me interesa». No enseña a usarla —para eso está el Video 2—: enseña **qué
problema resuelve** y que es real.

**Qué NO sale, nunca:**

- El **panel de plataforma** (`/_admin`) ni nada de Super Admin. Es nuestro.
- Datos de clientes reales. Solo la empresa de demostración.
- **Precios.** La página de planes no los lleva a propósito: la tarifa se
  acuerda al contratar.

---

## 1. Antes de grabar

### La aplicación

```bash
cd C:\Users\JC\Desktop\ERP_INFORMAL_GLOBAL\ERP_INFORMAL-GLOBAL
docker compose up -d
docker compose restart web
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo --reset
cd frontend && npm start
```

Espera a que `http://localhost:4300` cargue. **No sigas sin esto:** si el
servidor se quedó con código viejo, el membrete responde 404 y la grabación se
pierde a mitad.

### Un paso que cambia el video entero

Entra como **`co.admin` / `Andinas.Demo-2026`**, ve a **Membrete** y **sube un
logo**. Cualquier PNG sirve, mejor si es el de una constructora de mentira.

Sin logo, el desprendible del segundo 46 sale en blanco y negro y es el plano
que más vende de todo el video.

### El navegador

- Ventana **maximizada**, zoom al **100 %**.
- **Oculta la barra de marcadores** (Ctrl+Shift+B) y usa una ventana limpia,
  sin pestañas de más.
- Idioma de la aplicación en **español**.
- Cierra avisos del sistema, Slack, correo: cualquier notificación que aparezca
  arruina la toma.

### OBS Studio

| Ajuste | Valor |
|---|---|
| Escena | Una sola, con fuente **Captura de pantalla** (o Captura de ventana del navegador) |
| Resolución base y de salida | **1920 × 1080** |
| FPS | **30** |
| Formato de grabación | **MP4** |
| **Audio** | **Ninguno.** Ajustes → Audio → pon «Desactivado» en escritorio y en micrófono |
| Atajos | Ajustes → Atajos → **Iniciar grabación: F9** · **Detener grabación: F10** |

> **Lo del audio no es un detalle.** Si OBS graba audio, el archivo lleva una
> pista vacía que después pelea con la voz que vas a montar. Déjalo sin ninguna
> fuente de sonido.

---

## 2. El prompt para tu Claude de escritorio

Copia esto tal cual:

```
Vas a grabar un video de demostración de 90 segundos de una aplicación web que
ya está abierta en mi navegador, usando OBS Studio, que también está abierto.

REGLAS QUE NO SE ROMPEN:
1. No escribas ni toques nada fuera del navegador y de OBS.
2. No entres nunca a la dirección /_admin. Si la ves, ignórala.
3. El video es SOLO imagen. No hables, no actives micrófono, no pongas música.
4. Muévete despacio. Es un video, no una prueba de velocidad: un cursor que va
   a saltos se ve nervioso y resta credibilidad.
5. Respeta las esperas al segundo. Cada pantalla tiene un tiempo exacto porque
   después se le monta una voz encima y tiene que cuadrar.

ANTES DE EMPEZAR:
- Abre http://localhost:4300/login en el navegador, ventana maximizada.
- Comprueba que se ve el título "ERP INFORMAL GLOBAL".
- Vuelve a poner el foco en el navegador.

PARA GRABAR:
- Pulsa F9 para empezar. Espera 2 segundos quieto antes de la primera acción.
- Al terminar el último plano, espera 2 segundos quieto y pulsa F10.

EL PLAN DE RODAJE está en la tabla de abajo. Cada fila dice en qué segundo
empieza, qué hacer y cuánto quedarte quieto. "Quieto" significa no mover el
ratón: deja la pantalla limpia para que se lea.

[PEGA AQUÍ LA TABLA DE LA SECCIÓN 3]

Credenciales: usuario co.admin, contraseña Andinas.Demo-2026

Cuando termines, dime dónde quedó el archivo y cuánto dura. Si dura más de 95
segundos o menos de 85, dímelo: hay que repetirlo.
```

> **Si tu Claude de escritorio no puede mover el ratón ni el teclado**, no pasa
> nada: usa la tabla de la sección 3 tú mismo, con un cronómetro a la vista.
> Está escrita para que la siga una persona igual de bien.

---

## 3. El plan de rodaje

**Duración total: 90 segundos.** La columna «quieto» es lo que hay que esperar
*después* de la acción, sin mover el ratón.

| Desde | Pantalla | Qué hacer | Quieto |
|---|---|---|---|
| 0:00 | `/login` | Nada. La pantalla de ingreso con el logo, tal cual | 8 s |
| 0:08 | `/login` | Escribe `co.admin`, la contraseña, pulsa **Ingresar** | hasta cargar |
| 0:12 | **Inicio** | Deja ver el tablero: trabajadores activos, nóminas abiertas | 8 s |
| 0:20 | **Asistencia** | Clic en el menú. Deja ver la tabla de jornadas con horas y obra | 12 s |
| 0:32 | **Nómina** | Clic en el menú. Abre el periodo **1 al 15 de diciembre** | 6 s |
| 0:38 | Periodo | Baja despacio por la tabla de los 8 trabajadores. Clic en **«Ver cálculo»** de uno | 14 s |
| 0:52 | Periodo | Clic en **«Desprendible»** de Carlos Mejía. Abre el PDF descargado **a pantalla completa** | 14 s |
| 1:06 | **Finanzas** | Vuelve al navegador. Clic en el menú. Deja ver el costo por obra | 12 s |
| 1:18 | `/planes` | Abre `http://localhost:4300/planes`. Baja hasta que se vean **Colombia (COP)** y **Estados Unidos (USD)** | 12 s |
| 1:30 | — | Fin. Dos segundos quieto y **F10** | — |

**El plano del segundo 52 es el más importante del video.** Es un documento con
el logo de la empresa, las partidas, el neto y la firma. Que se vea entero,
grande y quieto. Si sale mal, repite el video.

---

## 4. Comprobación antes de dar el video por bueno

- [ ] Dura entre **85 y 95 segundos**.
- [ ] **No tiene pista de audio.**
- [ ] No aparece `/_admin` en ningún momento, ni en la barra de direcciones.
- [ ] El PDF del desprendible **lleva logo** y se lee.
- [ ] No se ve ninguna notificación del sistema ni otra ventana.
- [ ] No aparece ningún precio.

---

## 5. El guion — texto para el audio

**156 palabras · ritmo de lectura ~145 palabras por minuto · 90 segundos.**

Cada bloque está medido para que **quepa en su hueco** leyendo con calma. Los
corchetes son indicaciones y **no se leen**. Los silencios son los segundos en
que la imagen habla sola: respétalos, porque son los que hacen que todo cuadre.

---

**[0:00 – 0:10]**

> En una obra, las horas se apuntan a mano. Y de ahí a la nómina, alguien
> pierde el domingo con una calculadora.

**[0:10 – 0:12 · silencio]**

**[0:12 – 0:20]**

> ERP INFORMAL GLOBAL es asistencia y nómina para empresas de construcción.

**[0:20 – 0:32]**

> El trabajador marca con un código QR en la obra: entrada, salida, hora y
> sitio. Eso ya no se discute ni se apunta a mano.

**[0:32 – 0:38 · silencio: se abre la nómina]**

**[0:38 – 0:52]**

> La nómina se calcula sola con esas horas. Y no es una caja negra: cada pago se
> abre y enseña de dónde sale, concepto por concepto.

**[0:52 – 1:06]**

> Y cada trabajador recibe esto: su desprendible, con el logo, lo que cobra, lo
> que se le descuenta y la firma. Para entregar en mano o llevar al banco.

**[1:06 – 1:18]**

> Al cerrar la nómina, el costo llega solo a las finanzas de la obra. Siempre
> sabes cuánto lleva gastado cada proyecto.

**[1:18 – 1:30]**

> Liquidación informal por horas o nómina legal completa. Colombia en pesos,
> Estados Unidos en dólares. Mira los planes y escríbenos.

---

## 6. Cómo montar el audio con el video

1. Graba el audio leyendo la sección 5 **con el video delante**, siguiendo los
   corchetes. Mejor en una sola toma.
2. En tu editor, pon el video en una pista y el audio en otra.
3. Alinea **el segundo 0** de los dos.
4. Comprueba tres puntos de control: que en **0:20** estés diciendo lo del QR
   mientras se ve Asistencia; que en **0:52** empiece lo del desprendible justo
   cuando aparece el PDF; y que en **1:18** se vean los dos países.
5. Si algo se desvía más de un segundo, **no muevas el video**: vuelve a grabar
   esa frase un poco más rápido o más lenta. Es más fácil ajustar la voz.

> Si grabas el audio con una voz sintética, pásale el texto **bloque a bloque**
> y no entero: así puedes separar cada pieza y colocarla en su segundo exacto.
