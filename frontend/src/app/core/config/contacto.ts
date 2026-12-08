/**
 * Por dónde nos escribe quien quiere contratar.
 *
 * No hay pasarela de pago: el alta la hacemos nosotros, así que la pantalla de
 * planes tiene que terminar en una conversación. Está en un solo sitio porque
 * aparece en varias pantallas y porque un número de teléfono equivocado en una
 * de ellas no se nota hasta que alguien no llama.
 */
export const CONTACTO = {
  /** Como se marca en Colombia. */
  whatsappNacional: '320 282 8836',
  /** Como lo necesita wa.me: indicativo del país, sin signos. */
  whatsappE164: '573202828836',
  correo: 'admin@rolia.co',
} as const;

/** Enlace de WhatsApp con el mensaje ya escrito. */
export const whatsappUrl = (mensaje: string): string =>
  `https://wa.me/${CONTACTO.whatsappE164}?text=${encodeURIComponent(mensaje)}`;

/** Enlace de correo con asunto y cuerpo ya escritos. */
export const correoUrl = (asunto: string, cuerpo = ''): string => {
  const params = new URLSearchParams({ subject: asunto });
  if (cuerpo) params.set('body', cuerpo);
  return `mailto:${CONTACTO.correo}?${params.toString()}`;
};
