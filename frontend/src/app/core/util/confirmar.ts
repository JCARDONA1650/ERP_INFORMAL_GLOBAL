import { inject } from '@angular/core';

import { I18n } from '../i18n/i18n.service';

/**
 * `window.confirm`, pero en el idioma de la pantalla.
 *
 * El traductor trabaja sobre el DOM: ve los textos que Angular pinta, y no los
 * que el navegador muestra en un cuadro propio. Por eso las preguntas de
 * confirmación se quedaban en español aunque toda la aplicación estuviera en
 * inglés, y son justo las que **no** conviene leer a medias: son las que
 * desactivan a alguien, borran una entrega o se llevan un gasto por delante.
 *
 * Se usa desde un servicio o un componente, donde hay contexto de inyección:
 *
 *     private readonly preguntar = confirmador();
 *     …
 *     if (!this.preguntar(`¿Desactivar a ${nombre}?`)) return;
 *
 * Las frases con datos dentro se traducen con un patrón de `en.ts`; las que no
 * estén en el diccionario se preguntan en español, como el resto.
 */
export function confirmador(): (mensaje: string) => boolean {
  const i18n = inject(I18n);
  return (mensaje: string) => window.confirm(traducirPorLineas(i18n, mensaje));
}

/**
 * Traduce línea a línea.
 *
 * El traductor normaliza los espacios para buscar en el diccionario, así que
 * una pregunta de varias líneas se encontraría como un párrafo y volvería sin
 * saltos. Partiéndola, cada frase se busca —y se traduce— por su cuenta, y el
 * cuadro conserva su forma: la pregunta arriba, la consecuencia debajo.
 */
function traducirPorLineas(i18n: I18n, mensaje: string): string {
  return mensaje
    .split('\n')
    .map((linea) => (linea.trim() ? i18n.t(linea) : linea))
    .join('\n');
}
