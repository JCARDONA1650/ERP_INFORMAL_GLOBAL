import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { Login } from './login';

describe('Login', () => {
  let http: HttpTestingController;

  const setup = () => {
    localStorage.clear();
    TestBed.configureTestingModule({
      imports: [Login],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(Login);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const fill = (user: string, pass: string) => {
      (el.querySelector('#username') as HTMLInputElement).value = user;
      (el.querySelector('#username') as HTMLInputElement).dispatchEvent(new Event('input'));
      (el.querySelector('#password') as HTMLInputElement).value = pass;
      (el.querySelector('#password') as HTMLInputElement).dispatchEvent(new Event('input'));
    };
    const submit = async () => {
      (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
      fixture.detectChanges();
      await fixture.whenStable();
    };
    return { fixture, el, fill, submit };
  };

  afterEach(() => http.verify());

  it('ofrece ver los planes a quien todavía no es cliente', () => {
    const { el } = setup();
    const enlace = Array.from(el.querySelectorAll('a')).find((a) =>
      a.textContent?.includes('Mira los planes'),
    ) as HTMLAnchorElement | undefined;
    expect(enlace).toBeDefined();
    expect(enlace!.getAttribute('href')).toBe('/planes');
  });

  it('no envía si el formulario está vacío y muestra avisos', async () => {
    const { fixture, el, submit } = setup();
    await submit();
    fixture.detectChanges();
    http.expectNone('/api/auth/login/');
    expect(el.textContent).toContain('Ingresa tu usuario.');
  });

  it('muestra mensaje genérico ante credenciales inválidas', async () => {
    const { fixture, el, fill, submit } = setup();
    fill('sup', 'mala');
    await submit();
    http.expectOne('/api/auth/login/').flush({}, { status: 401, statusText: 'Unauthorized' });
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('Usuario o contraseña inválidos.');
  });

  it('informa cuando se superó el límite de intentos', async () => {
    const { fixture, el, fill, submit } = setup();
    fill('sup', 'mala');
    await submit();
    http.expectOne('/api/auth/login/').flush({}, { status: 429, statusText: 'Too Many Requests' });
    fixture.detectChanges();
    expect(el.textContent).toContain('Demasiados intentos');
  });

  it('repite la espera que dice el servidor, para no contradecirlo', async () => {
    const { fixture, el, fill, submit } = setup();
    fill('sup', 'mala');
    await submit();
    http.expectOne('/api/auth/login/').flush(
      { detail: 'Demasiados intentos. Espera 20 segundos e inténtalo de nuevo.' },
      { status: 429, statusText: 'Too Many Requests' },
    );
    fixture.detectChanges();
    expect(el.textContent).toContain('Espera 20 segundos');
  });

  it('a un usuario desactivado le dice por qué, no que no hay servidor', async () => {
    const { fixture, el, fill, submit } = setup();
    fill('rrhh', 'buena');
    await submit();
    http.expectOne('/api/auth/login/').flush(
      {
        non_field_errors: [
          'Tu usuario está desactivado o no pertenece a ninguna empresa activa. ' +
            'Habla con el administrador de tu empresa.',
        ],
      },
      { status: 400, statusText: 'Bad Request' },
    );
    fixture.detectChanges();
    const aviso = el.querySelector('[role="alert"]')?.textContent ?? '';
    expect(aviso).toContain('Tu usuario está desactivado');
    expect(aviso).not.toContain('No se pudo conectar');
  });

  it('distingue el servidor caído de la falta de conexión', async () => {
    const { fixture, el, fill, submit } = setup();
    fill('sup', 'buena');
    await submit();
    // Con el backend parado, el proxy de desarrollo contesta 504: la red
    // funciona, lo que no hay es nadie al otro lado.
    http.expectOne('/api/auth/login/').flush('', { status: 504, statusText: 'Gateway Timeout' });
    fixture.detectChanges();
    const aviso = el.querySelector('[role="alert"]')?.textContent ?? '';
    expect(aviso).toContain('El servidor no está respondiendo');
    expect(aviso).not.toContain('No se pudo conectar');
  });

  it('un 500 no se disfraza de servidor caído: respondió, y falló', async () => {
    const { fixture, el, fill, submit } = setup();
    fill('sup', 'buena');
    await submit();
    http.expectOne('/api/auth/login/').flush('', { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    const aviso = el.querySelector('[role="alert"]')?.textContent ?? '';
    expect(aviso).toContain('Algo falló en el servidor');
    expect(aviso).not.toContain('no está respondiendo');
  });

  it('sin respuesta del servidor sí habla de conexión', async () => {
    const { fixture, el, fill, submit } = setup();
    fill('sup', 'mala');
    await submit();
    http.expectOne('/api/auth/login/').error(new ProgressEvent('error'), { status: 0 });
    fixture.detectChanges();
    expect(el.textContent).toContain('No se pudo conectar con el servidor.');
  });

  it('con credenciales correctas navega a la ruta segura', async () => {
    const { fill, submit } = setup();
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fill('sup', 'ok');
    await submit();
    http.expectOne('/api/auth/login/').flush({
      access: 'A',
      refresh: 'R',
      user: { id: 1, username: 'sup', full_name: 'S', roles: ['Supervisor'] },
    });
    expect(navigate).toHaveBeenCalledWith('/');
  });
});
