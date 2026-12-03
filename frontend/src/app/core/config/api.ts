/** Base de la API. Mismo origen: en desarrollo la sirve el proxy (proxy.conf.json). */
export const API_URL = '/api';

/**
 * Rutas que no pertenecen a ninguna empresa: estado del servicio y autenticación,
 * que ocurre antes de saber a qué empresa entra la persona. Todo lo demás cuelga
 * de `/api/t/<empresa>/` y lo reescribe `tenantInterceptor`.
 */
export const GLOBAL_ENDPOINTS = [`${API_URL}/auth/`, `${API_URL}/health/`];

export const isGlobalEndpoint = (url: string): boolean =>
  GLOBAL_ENDPOINTS.some((prefix) => url.startsWith(prefix));

/** `/api/employees/` + `acme` → `/api/t/acme/employees/` */
export const withCompany = (url: string, slug: string): string =>
  `${API_URL}/t/${slug}/${url.slice(API_URL.length + 1)}`;
