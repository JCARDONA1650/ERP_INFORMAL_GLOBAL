import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { AdminCompanies } from './admin-companies';

const EMPRESA = (over: object = {}) => ({
  id: 1, name: 'Constructora QA Global', slug: 'constructora-qa-global', country: 'CO',
  currency: 'COP', timezone: 'America/Bogota', language: 'es', tax_id: '', contact_email: '',
  active: true, created_at: '2026-12-08', subscription: null, usage: {}, members: 0, admins: 0,
  ...over,
});

describe('AdminCompanies', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<AdminCompanies>;
  let el: HTMLElement;

  const setup = (empresa: object = EMPRESA()) => {
    TestBed.configureTestingModule({
      imports: [AdminCompanies],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(AdminCompanies);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/admin/companies/').flush({ count: 1, results: [empresa] });
    http.expectOne((r) => r.url === '/api/admin/plans/').flush({ count: 0, results: [] });
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
  };
  const btn = (texto: string) =>
    Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === texto) as HTMLButtonElement;

  afterEach(() => http.verify());

  it('avisa de la empresa en la que no puede entrar nadie', () => {
    setup();
    expect(el.querySelector('tbody tr')?.textContent).toContain('Sin administrador');
    expect(btn('Crear administrador')).toBeTruthy();
  });

  it('con administrador no avisa, y el botón solo los lista', () => {
    setup(EMPRESA({ admins: 1, members: 1 }));
    expect(el.querySelector('tbody tr')?.textContent).not.toContain('Sin administrador');
    expect(btn('Administradores')).toBeTruthy();
  });

  it('crea el primer administrador y enseña su clave temporal una sola vez', () => {
    setup();
    btn('Crear administrador').click();
    fixture.detectChanges();
    http.expectOne('/api/admin/companies/constructora-qa-global/admins/').flush([]);
    fixture.detectChanges();

    const usuario = el.querySelector('input[formControlName="username"]') as HTMLInputElement;
    usuario.value = 'qa.admin';
    usuario.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    (el.querySelector('form button[type="submit"]') as HTMLButtonElement).click();

    const alta = http.expectOne((r) => r.method === 'POST' && r.url.endsWith('/admins/'));
    expect(alta.request.body.username).toBe('qa.admin');
    alta.flush({
      id: 9, username: 'qa.admin', first_name: '', last_name: '', email: '',
      is_active: true, must_change_password: true, temp_password: 'Temporal123x',
    });
    // Tras el alta, la pantalla se recarga.
    http.expectOne((r) => r.url === '/api/admin/companies/').flush({ count: 1, results: [EMPRESA({ admins: 1 })] });
    fixture.detectChanges();

    expect(el.textContent).toContain('Temporal123x');
    btn('Listo, ya la anoté').click();
    fixture.detectChanges();
    expect(el.textContent).not.toContain('Temporal123x');
  });

  it('el error del alta sale dentro del diálogo, junto al botón', () => {
    setup();
    btn('Crear administrador').click();
    fixture.detectChanges();
    http.expectOne('/api/admin/companies/constructora-qa-global/admins/').flush([]);
    fixture.detectChanges();

    const usuario = el.querySelector('input[formControlName="username"]') as HTMLInputElement;
    usuario.value = 'co.admin';
    usuario.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    (el.querySelector('form button[type="submit"]') as HTMLButtonElement).click();
    http.expectOne((r) => r.method === 'POST' && r.url.endsWith('/admins/')).flush(
      { detail: 'Ya existe un usuario con ese nombre en la plataforma. Elige otro.' },
      { status: 400, statusText: 'Bad Request' },
    );
    fixture.detectChanges();

    // Dentro del panel abierto, no arriba del todo: ahí no se ve, y el
    // formulario parecía no haber hecho nada.
    const panel = el.querySelector('[data-dialogo]') as HTMLElement;
    expect(panel.textContent).toContain('Ya existe un usuario con ese nombre');
    expect(panel.querySelector('.alert--dialogo')).not.toBeNull();
    // Y el diálogo sigue abierto, con lo tecleado donde estaba.
    expect((el.querySelector('input[formControlName="username"]') as HTMLInputElement).value).toBe(
      'co.admin',
    );
  });

  it('propone un identificador que conserva el nombre entero', () => {
    setup();
    btn('Nueva empresa').click();
    fixture.detectChanges();
    const nombre = el.querySelector('#name') as HTMLInputElement;
    nombre.value = 'Constructora QA Global';
    nombre.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect((el.querySelector('#slug') as HTMLInputElement).value).toBe('constructora-qa-global');
  });
});
