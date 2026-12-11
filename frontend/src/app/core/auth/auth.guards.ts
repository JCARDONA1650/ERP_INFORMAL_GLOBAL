import { inject } from '@angular/core';
import { ActivatedRouteSnapshot, CanActivateFn, Router } from '@angular/router';

import { CompanyService } from '../tenant/company.service';
import { Role } from './auth.models';
import { AuthService } from './auth.service';

/** Exige sesión; si no hay, envía al login recordando la ruta pedida. */
export const authGuard: CanActivateFn = (_route, state) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  if (!auth.isAuthenticated()) {
    return router.createUrlTree(['/login'], { queryParams: { returnUrl: state.url } });
  }
  // Con contraseña temporal, lo único permitido es cambiarla.
  return auth.user()?.must_change_password ? router.createUrlTree(['/cambiar-clave']) : true;
};

/** Solo exige sesión (para la pantalla de cambio de contraseña obligatorio). */
export const sessionGuard: CanActivateFn = (_route, state) =>
  inject(AuthService).isAuthenticated()
    ? true
    : inject(Router).createUrlTree(['/login'], { queryParams: { returnUrl: state.url } });

/** Para el login: si ya hay sesión, va a elegir empresa. */
export const guestGuard: CanActivateFn = () =>
  inject(AuthService).isAuthenticated() ? inject(Router).createUrlTree(['/']) : true;

/**
 * Fija la empresa de la URL como la activa.
 *
 * Si el usuario no tiene acceso a ese slug no se entra: el servidor lo
 * rechazaría igualmente con 403, pero así no se pinta media pantalla antes.
 */
export const companyGuard: CanActivateFn = (route: ActivatedRouteSnapshot) => {
  const slug = companySlugOf(route);
  const companies = inject(CompanyService);
  const router = inject(Router);

  if (!slug || !companies.canOpen(slug)) {
    companies.clear();
    // Con el motivo: volver al selector sin más parece que la aplicación falló.
    return router.createUrlTree(['/empresas'], {
      queryParams: slug ? { sinAcceso: slug } : {},
    });
  }
  companies.select(slug);
  return true;
};

/**
 * Panel de la plataforma: solo el equipo de desarrollo.
 *
 * No depende de ninguna empresa; el servidor lo vuelve a comprobar en cada
 * llamada a `/api/admin/`.
 */
export const superAdminGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  if (!auth.isAuthenticated()) return inject(Router).createUrlTree(['/login']);
  return auth.user()?.is_superuser ? true : inject(Router).createUrlTree(['/empresas']);
};

/** Exige alguno de los roles dados **en la empresa activa** (el SuperAdmin siempre pasa). */
export const roleGuard =
  (...roles: Role[]): CanActivateFn =>
  (route) => {
    const companies = inject(CompanyService);
    if (companies.hasAnyRole(roles)) return true;
    const slug = companies.slug() || companySlugOf(route);
    return inject(Router).createUrlTree([`/${slug}/forbidden`]);
  };

/** Busca el parámetro `company` subiendo por la jerarquía de rutas. */
export const companySlugOf = (route: ActivatedRouteSnapshot | null): string => {
  for (let current = route; current; current = current.parent) {
    const slug = current.paramMap.get('company');
    if (slug) return slug;
  }
  return '';
};

/** Solo acepta rutas internas como destino tras el login (evita open redirect). */
export const safeReturnUrl = (url: string | null): string =>
  url && url.startsWith('/') && !url.startsWith('//') ? url : '/';
