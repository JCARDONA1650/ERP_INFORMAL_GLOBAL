import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { CompanyService } from './company.service';
import { tenantInterceptor } from './tenant.interceptor';

describe('tenantInterceptor', () => {
  let http: HttpTestingController;
  let client: HttpClient;
  let companies: CompanyService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([tenantInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    client = TestBed.inject(HttpClient);
    companies = TestBed.inject(CompanyService);
  });

  afterEach(() => http.verify());

  it('pone la empresa activa en las llamadas de negocio', () => {
    companies.select('acme');
    client.get('/api/employees/').subscribe();
    http.expectOne('/api/t/acme/employees/').flush([]);
  });

  it('conserva la cadena de consulta', () => {
    companies.select('acme');
    client.get('/api/attendance/?date=2026-12-01').subscribe();
    http.expectOne('/api/t/acme/attendance/?date=2026-12-01').flush([]);
  });

  it('no toca las rutas sin empresa (autenticación y estado)', () => {
    companies.select('acme');
    client.post('/api/auth/login/', {}).subscribe();
    http.expectOne('/api/auth/login/').flush({});
    client.get('/api/health/').subscribe();
    http.expectOne('/api/health/').flush({});
  });

  it('no vuelve a prefijar una URL que ya trae empresa', () => {
    companies.select('acme');
    client.get('/api/t/acme/attendance/9/photo/').subscribe();
    http.expectOne('/api/t/acme/attendance/9/photo/').flush({});
  });

  it('deja pasar lo que no es de la API', () => {
    companies.select('acme');
    client.get('/assets/logo.svg').subscribe();
    http.expectOne('/assets/logo.svg').flush({});
  });

  it('falla de forma visible si se pide un dato de empresa sin empresa activa', () => {
    companies.clear();
    let error: unknown;
    client.get('/api/employees/').subscribe({ error: (e: unknown) => (error = e) });
    expect((error as Error)?.message).toMatch(/sin empresa activa/i);
  });

  it('al cambiar de empresa cambia el destino de las llamadas', () => {
    companies.select('uno');
    client.get('/api/projects/').subscribe();
    http.expectOne('/api/t/uno/projects/').flush([]);

    companies.select('dos');
    client.get('/api/projects/').subscribe();
    http.expectOne('/api/t/dos/projects/').flush([]);
  });

  it('los avisos no cuelgan de la empresa: son de la persona', () => {
    // Antes se reescribían a /api/t/<empresa>/notifications/ y respondían 404
    // en cada carga de pantalla.
    client.get('/api/notifications/').subscribe();
    http.expectOne('/api/notifications/').flush({ results: [], unread: 0 });
  });
});
