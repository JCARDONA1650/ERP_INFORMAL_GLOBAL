import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

import { CompanyService } from '../tenant/company.service';

/** Ruta de la pantalla que explica el bloqueo. */
export const EXPIRED_PATH = 'plan-vencido';

/**
 * El servidor responde 402 cuando la empresa no tiene el plan vigente.
 *
 * Es un estado distinto de 401 (no hay sesión) y de 403 (falta de permisos): la
 * persona está bien identificada y con sus permisos intactos; lo que no está
 * vigente es el plan de su empresa. Por eso lleva a una pantalla propia en vez de
 * cerrar la sesión o decir «sin permisos», que confundiría a quien no tiene
 * manera de arreglarlo desde ahí.
 */
export const expiredInterceptor: HttpInterceptorFn = (req, next) => {
  // Se resuelven aquí, no dentro del `catchError`: ese callback se ejecuta más
  // tarde, ya fuera del contexto de inyección.
  const companies = inject(CompanyService);
  const router = inject(Router);

  return next(req).pipe(
    catchError((error: unknown) => {
      if (error instanceof HttpErrorResponse && error.status === 402) {
        const slug = companies.slug();
        if (slug && !router.url.endsWith(`/${EXPIRED_PATH}`)) {
          void router.navigate(['/', slug, EXPIRED_PATH]);
        }
      }
      return throwError(() => error);
    }),
  );
};
