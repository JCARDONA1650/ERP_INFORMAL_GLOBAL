#!/bin/sh
# Lanza los avisos de vencimiento una vez al día, a la hora indicada.
#
# No se usa cron del sistema para no meter un demonio más en la imagen: el
# comando es idempotente, así que ejecutarlo de más no duplica avisos y un
# reinicio del contenedor no causa ningún daño.
#
#   NOTIFY_HOUR  hora local a la que se avisa (0-23, por defecto 8)
set -eu

HORA="${NOTIFY_HOUR:-8}"

segundos_hasta_la_hora() {
    ahora=$(date +%s)
    hoy=$(date +%Y-%m-%d)
    objetivo=$(date -d "$hoy $HORA:00:00" +%s 2>/dev/null || echo "")
    if [ -z "$objetivo" ] || [ "$objetivo" -le "$ahora" ]; then
        objetivo=$(date -d "$hoy $HORA:00:00 + 1 day" +%s)
    fi
    echo $((objetivo - ahora))
}

echo "Avisos de vencimiento: se ejecutarán cada día a las ${HORA}:00."
while true; do
    espera=$(segundos_hasta_la_hora)
    echo "Próxima ejecución en ${espera}s."
    sleep "$espera"
    python manage.py notify_expirations || echo "El aviso de hoy falló; se reintenta mañana."
done
