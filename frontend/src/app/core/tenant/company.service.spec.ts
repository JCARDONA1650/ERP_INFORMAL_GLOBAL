import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { Company, Role } from '../auth/auth.models';
import { AuthService } from '../auth/auth.service';
import { I18n } from '../i18n/i18n.service';
import { CompanyService } from './company.service';

const company = (slug: string, role: Role | null, country: 'CO' | 'US'): Company => ({
  slug,
  name: slug.toUpperCase(),
  country,
  currency: country === 'CO' ? 'COP' : 'USD',
  language: country === 'CO' ? 'es' : 'en',
  timezone: country === 'CO' ? 'America/Bogota' : 'America/New_York',
  role,
});

describe('CompanyService', () => {
  let companies: CompanyService;
  let auth: AuthService;
  let i18n: I18n;

  const setCompanies = (list: Company[]) =>
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (auth as any)._user.set({
      id: 1,
      username: 'u',
      full_name: 'U',
      roles: [],
      companies: list,
    });

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    auth = TestBed.inject(AuthService);
    i18n = TestBed.inject(I18n);
    companies = TestBed.inject(CompanyService);
  });

  it('sin sesión no hay empresa ni rol', () => {
    expect(companies.current()).toBeNull();
    expect(companies.role()).toBeNull();
    expect(companies.available()).toEqual([]);
  });

  it('resuelve la empresa activa a partir del slug', () => {
    const andinas = company('andinas', 'Administrador', 'CO');
    setCompanies([andinas, company('ambugroup', 'Supervisor', 'US')]);
    companies.select('andinas');
    expect(companies.current()).toEqual(andinas);
    expect(companies.role()).toBe('Administrador');
  });

  it('el rol cambia al cambiar de empresa', () => {
    setCompanies([company('andinas', 'Administrador', 'CO'), company('ambugroup', 'Supervisor', 'US')]);
    companies.select('andinas');
    expect(companies.hasAnyRole(['Administrador'])).toBe(true);
    companies.select('ambugroup');
    expect(companies.hasAnyRole(['Administrador'])).toBe(false);
    expect(companies.hasAnyRole(['Supervisor'])).toBe(true);
  });

  it('el SuperAdmin pasa cualquier rol', () => {
    setCompanies([company('andinas', 'SuperAdmin', 'CO')]);
    companies.select('andinas');
    expect(companies.hasAnyRole(['RRHH'])).toBe(true);
  });

  it('canOpen distingue las empresas del usuario', () => {
    setCompanies([company('andinas', 'RRHH', 'CO')]);
    expect(companies.canOpen('andinas')).toBe(true);
    expect(companies.canOpen('ajena')).toBe(false);
  });

  it('link construye rutas dentro de la empresa activa', () => {
    setCompanies([company('andinas', 'RRHH', 'CO')]);
    companies.select('andinas');
    expect(companies.link('nomina')).toEqual(['/', 'andinas', 'nomina']);
    expect(companies.link('nomina', 7)).toEqual(['/', 'andinas', 'nomina', 7]);
  });

  // ── idioma propio del país ──

  it('una empresa colombiana abre en español y una de EE. UU. en inglés', () => {
    setCompanies([company('andinas', 'RRHH', 'CO'), company('ambugroup', 'RRHH', 'US')]);
    companies.select('ambugroup');
    expect(i18n.lang()).toBe('en');
    companies.select('andinas');
    expect(i18n.lang()).toBe('es');
  });

  it('si la persona eligió idioma antes de entrar, su elección manda sobre el país', () => {
    setCompanies([company('ambugroup', 'RRHH', 'US')]);
    i18n.set('es');
    companies.select('ambugroup');
    expect(i18n.lang()).toBe('es');
  });

  it('lo que elige dentro de una empresa no se lleva a la otra', () => {
    setCompanies([company('ambugroup', 'RRHH', 'US'), company('andinas', 'RRHH', 'CO')]);
    companies.select('ambugroup');
    i18n.set('es'); // cambia de idioma estando dentro de la empresa de EE. UU.

    companies.select('andinas');
    expect(i18n.lang()).toBe('es'); // la colombiana abre en el suyo

    companies.select('ambugroup');
    expect(i18n.lang()).toBe('es'); // y la de EE. UU. recuerda lo que eligió allí
  });
});
