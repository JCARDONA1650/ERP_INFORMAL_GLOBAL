import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRouteSnapshot,
  Router,
  RouterStateSnapshot,
  UrlTree,
  convertToParamMap,
  provideRouter,
} from '@angular/router';

import { CompanyService } from '../tenant/company.service';
import { Company, Role } from './auth.models';
import {
  authGuard,
  companyGuard,
  guestGuard,
  roleGuard,
  safeReturnUrl,
  sessionGuard,
  superAdminGuard,
} from './auth.guards';
import { AuthService } from './auth.service';

const state = (url: string) => ({ url }) as RouterStateSnapshot;

/** Snapshot de ruta con el parámetro `company`, como lo entrega el router real. */
const routeWith = (slug?: string) =>
  ({
    paramMap: convertToParamMap(slug ? { company: slug } : {}),
    parent: null,
  }) as unknown as ActivatedRouteSnapshot;

const route = routeWith();

const company = (slug: string, role: Role | null): Company => ({
  slug,
  name: slug.toUpperCase(),
  country: 'US',
  currency: 'USD',
  language: 'en',
  timezone: 'America/New_York',
  role,
});

describe('guards', () => {
  let auth: AuthService;
  let companies: CompanyService;
  let router: Router;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    auth = TestBed.inject(AuthService);
    companies = TestBed.inject(CompanyService);
    router = TestBed.inject(Router);
  });

  const setUser = (role: Role | null, slugs = ['demo']) =>
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (auth as any)._user.set({
      id: 1,
      username: 'u',
      full_name: 'U',
      roles: role ? [role] : [],
      companies: slugs.map((slug) => company(slug, role)),
    });

  const run = (guard: ReturnType<typeof roleGuard>, url = '/x', snapshot = route) =>
    TestBed.runInInjectionContext(() => guard(snapshot, state(url)));

  it('authGuard envía al login con returnUrl si no hay sesión', () => {
    const result = run(authGuard, '/demo/proyectos') as UrlTree;
    expect(router.serializeUrl(result)).toBe('/login?returnUrl=%2Fdemo%2Fproyectos');
  });

  it('authGuard deja pasar con sesión', () => {
    setUser('Supervisor');
    expect(run(authGuard)).toBe(true);
  });

  it('authGuard envía a cambiar la contraseña temporal antes que a cualquier pantalla', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (auth as any)._user.set({
      id: 1,
      username: 'u',
      full_name: 'U',
      roles: ['RRHH'],
      companies: [company('demo', 'RRHH')],
      must_change_password: true,
    });
    expect(router.serializeUrl(run(authGuard, '/demo/nomina') as UrlTree)).toBe('/cambiar-clave');
    expect(run(sessionGuard, '/cambiar-clave')).toBe(true);
  });

  it('guestGuard redirige al inicio si ya hay sesión', () => {
    expect(run(guestGuard)).toBe(true);
    setUser('Supervisor');
    expect(router.serializeUrl(run(guestGuard) as UrlTree)).toBe('/');
  });

  // ── empresa ──

  it('companyGuard activa la empresa de la URL', () => {
    setUser('Administrador', ['demo', 'otra']);
    expect(run(companyGuard, '/demo/inicio', routeWith('demo'))).toBe(true);
    expect(companies.slug()).toBe('demo');
  });

  it('companyGuard rechaza una empresa a la que no se tiene acceso', () => {
    setUser('Administrador', ['demo']);
    const result = run(companyGuard, '/ajena/inicio', routeWith('ajena')) as UrlTree;
    // Lleva el slug pedido para poder decir a qué empresa no se tiene acceso.
    expect(router.serializeUrl(result)).toBe('/empresas?sinAcceso=ajena');
    expect(companies.slug()).toBe('');
  });

  it('companyGuard sin slug manda a elegir empresa', () => {
    setUser('Administrador');
    expect(router.serializeUrl(run(companyGuard, '/', route) as UrlTree)).toBe('/empresas');
  });

  // ── roles, ya dentro de una empresa ──

  it('roleGuard usa el rol de la empresa activa y bloquea los demás', () => {
    setUser('Supervisor');
    companies.select('demo');
    expect(run(roleGuard('Supervisor'))).toBe(true);
    expect(router.serializeUrl(run(roleGuard('Administrador')) as UrlTree)).toBe('/demo/forbidden');
  });

  it('roleGuard deja pasar al SuperAdmin', () => {
    setUser('SuperAdmin');
    companies.select('demo');
    expect(run(roleGuard('RRHH'))).toBe(true);
  });

  it('el rol depende de la empresa: Administrador en una, Supervisor en otra', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (auth as any)._user.set({
      id: 1,
      username: 'u',
      full_name: 'U',
      roles: [],
      companies: [company('uno', 'Administrador'), company('dos', 'Supervisor')],
    });
    companies.select('uno');
    expect(run(roleGuard('Administrador'))).toBe(true);
    companies.select('dos');
    expect(router.serializeUrl(run(roleGuard('Administrador')) as UrlTree)).toBe('/dos/forbidden');
    expect(run(roleGuard('Supervisor'))).toBe(true);
  });

  // ── panel de la plataforma ──

  it('superAdminGuard deja pasar solo al Super Admin', () => {
    setUser('Administrador');
    expect(router.serializeUrl(run(superAdminGuard, '/_admin') as UrlTree)).toBe('/empresas');

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (auth as any)._user.set({
      id: 1,
      username: 'root',
      full_name: 'Root',
      roles: [],
      companies: [],
      is_superuser: true,
    });
    expect(run(superAdminGuard, '/_admin')).toBe(true);
  });

  it('superAdminGuard sin sesión manda al login', () => {
    expect(router.serializeUrl(run(superAdminGuard, '/_admin') as UrlTree)).toBe('/login');
  });

  it('safeReturnUrl solo acepta rutas internas', () => {
    expect(safeReturnUrl('/proyectos')).toBe('/proyectos');
    expect(safeReturnUrl('//malo.com')).toBe('/');
    expect(safeReturnUrl('https://malo.com')).toBe('/');
    expect(safeReturnUrl(null)).toBe('/');
  });
});
