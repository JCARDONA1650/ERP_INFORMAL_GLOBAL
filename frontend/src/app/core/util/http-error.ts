import { HttpErrorResponse } from '@angular/common/http';

/** Convierte un error de la API en un mensaje legible (detalle, primer error de campo o genérico). */
export function apiErrorMessage(err: unknown, fallback = 'No se pudo completar la operación.'): string {
  if (!(err instanceof HttpErrorResponse)) return fallback;
  if (err.status === 0) return 'Sin conexión con el servidor.';
  if (err.status === 403) return 'No tienes permisos para esta acción.';
  const body = err.error;
  if (body && typeof body === 'object') {
    if (typeof body.detail === 'string') return body.detail;
    const primero = primerTexto(body);
    if (primero) return primero;
  }
  return fallback;
}

/**
 * El primer mensaje que haya, por hondo que esté.
 *
 * DRF anida los errores igual que los datos: los de `country_data` llegan como
 * `{country_data: {depreciacion_anual_pct: ['Escribe un número.']}}`. Mirando
 * solo un nivel se encontraba un objeto, no un texto, y la pantalla acababa
 * diciendo «No se pudo completar la operación».
 */
function primerTexto(valor: unknown): string | null {
  if (typeof valor === 'string') return valor;
  if (Array.isArray(valor)) {
    for (const hijo of valor) {
      const texto = primerTexto(hijo);
      if (texto) return texto;
    }
    return null;
  }
  if (valor && typeof valor === 'object') {
    for (const hijo of Object.values(valor)) {
      const texto = primerTexto(hijo);
      if (texto) return texto;
    }
  }
  return null;
}
