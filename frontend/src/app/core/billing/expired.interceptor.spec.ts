import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { CompanyService } from '../tenant/company.service';
import { expiredInterceptor } from './expired.interceptor';

describe('expiredInterceptor', () => {
  let http: HttpTestingController;
  let client: HttpClient;
  let companies: CompanyService;
  let router: Router;
  let navegado: readonly unknown[] | null;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([expiredInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    client = TestBed.inject(HttpClient);
    companies = TestBed.inject(CompanyService);
    router = TestBed.inject(Router);

    navegado = null;
    vi.spyOn(router, 'navigate').mockImplementation((comandos: readonly unknown[]) => {
      navegado = comandos;
      return Promise.resolve(true);
    });
  });

  afterEach(() => http.verify());

  const fallar = (status: number) => {
    let error: unknown;
    client.get('/api/t/acme/projects/').subscribe({ error: (e: unknown) => (error = e) });
    http.expectOne('/api/t/acme/projects/').flush({}, { status, statusText: 'x' });
    return error;
  };

  it('un 402 lleva a la pantalla de plan vencido', () => {
    companies.select('acme');
    fallar(402);
    expect(navegado).toEqual(['/', 'acme', 'plan-vencido']);
  });

  it('el error sigue llegando a quien llamó', () => {
    companies.select('acme');
    expect(fallar(402)).toBeTruthy();
  });

  it('no se mete con otros errores', () => {
    companies.select('acme');
    for (const status of [400, 401, 403, 404, 409, 500]) {
      fallar(status);
      expect(navegado, `status ${status}`).toBeNull();
    }
  });

  it('sin empresa activa no redirige a ninguna parte', () => {
    companies.clear();
    fallar(402);
    expect(navegado).toBeNull();
  });

  it('no vuelve a navegar si ya está en la pantalla de bloqueo', () => {
    companies.select('acme');
    vi.spyOn(router, 'url', 'get').mockReturnValue('/acme/plan-vencido');
    fallar(402);
    expect(navegado).toBeNull();
  });

  it('una respuesta correcta pasa sin tocar nada', () => {
    companies.select('acme');
    client.get('/api/t/acme/projects/').subscribe();
    http.expectOne('/api/t/acme/projects/').flush({ results: [] });
    expect(navegado).toBeNull();
  });
});
