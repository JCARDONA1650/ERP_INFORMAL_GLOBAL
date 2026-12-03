import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { throwError } from 'rxjs';

import { API_URL, isGlobalEndpoint, withCompany } from '../config/api';
import { CompanyService } from './company.service';

/**
 * Pone la empresa activa en toda llamada a la API: `/api/employees/` sale como
 * `/api/t/acme/employees/`.
 *
 * Se hace aquí y no en cada servicio por la misma razón que en el servidor el
 * filtro vive en el manager: un servicio nuevo que olvide el prefijo no acabaría
 * apuntando a otra empresa, simplemente no existe esa posibilidad.
 */
export const tenantInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.startsWith(`${API_URL}/`) || isGlobalEndpoint(req.url)) {
    return next(req);
  }
  // Ya viene con empresa (por ejemplo, una URL que devolvió el propio servidor).
  if (req.url.startsWith(`${API_URL}/t/`)) {
    return next(req);
  }

  const slug = inject(CompanyService).slug();
  if (!slug) {
    // Señal clara de un error de programación: se pidió un dato de empresa sin
    // haber entrado en ninguna. El error viaja por el canal de error de la
    // petición, como cualquier otro fallo, en vez de romper el hilo.
    return throwError(() => new Error(`Llamada a ${req.url} sin empresa activa.`));
  }
  return next(req.clone({ url: withCompany(req.url, slug) }));
};
