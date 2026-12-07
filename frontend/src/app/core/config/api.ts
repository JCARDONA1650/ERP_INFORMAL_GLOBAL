/** Base de la API. Mismo origen: en desarrollo la sirve el proxy (proxy.conf.json). */
export const API_URL = '/api';

/**
 * Rutas que no pertenecen a ninguna empresa: el estado del servicio, la
 * autenticación —que ocurre antes de saber a qué empresa entra la persona— y el
 * panel de la plataforma, que trabaja con todas las empresas a la vez. Todo lo
 * demás cuelga de `/api/t/<empresa>/` y lo reescribe `tenantInterceptor`.
 */
export const GLOBAL_ENDPOINTS = [
  `${API_URL}/auth/`,
  `${API_URL}/health/`,
  // Los planes los mira quien todavía no es cliente: no hay empresa que poner.
  `${API_URL}/plans/`,
  `${API_URL}/admin/`,
  // Los avisos son de la persona, no de una empresa: puede tenerlos de varias.
  `${API_URL}/notifications/`,
];

export const isGlobalEndpoint = (url: string): boolean =>
  GLOBAL_ENDPOINTS.some((prefix) => url.startsWith(prefix));

/** `/api/employees/` + `acme` → `/api/t/acme/employees/` */
export const withCompany = (url: string, slug: string): string =>
  `${API_URL}/t/${slug}/${url.slice(API_URL.length + 1)}`;
