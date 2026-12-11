import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { Role } from '../../core/auth/auth.models';
import { signInAs } from '../../core/testing/tenant-spec';
import { PpePage } from './ppe-page';

const page = (results: unknown[]) => ({ count: results.length, next: null, previous: null, results });

const OBRA = { id: 1, name: 'Torre Chapinero', slug: 'torre', active: true };
const JUAN = { id: 5, full_name: 'Juan Pérez', document_id: 'CO-100', active: true };
const ANA = { id: 6, full_name: 'Ana Gómez', document_id: 'CO-200', active: true };

const ENTREGA = {
  id: 11, employee: 5, employee_name: 'Juan Pérez', item: 'Botas con puntera',
  size: '42', quantity: '1.00', delivered_on: '2026-12-05', project: 1,
  project_name: 'Torre Chapinero', signed: true, notes: '', created_at: '',
};

describe('PpePage', () => {
  let http: HttpTestingController;

  const setup = (
    entregas: unknown[] = [ENTREGA],
    { rol = 'Administrador' as Role, pendientes = [] as unknown[] } = {},
  ) => {
    TestBed.configureTestingModule({
      imports: [PpePage],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    signInAs(rol);
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(PpePage);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/employees/').flush(page([JUAN, ANA]));
    http.expectOne((r) => r.url === '/api/projects/').flush(page([OBRA]));
    http
      .expectOne((r) => r.url === '/api/ppe-deliveries/pending/')
      .flush({ days: 120, workers: pendientes });
    http.expectOne((r) => r.url === '/api/ppe-deliveries/').flush(page(entregas));
    fixture.detectChanges();
    return { fixture, el: fixture.nativeElement as HTMLElement };
  };

  const boton = (el: HTMLElement, texto: string) =>
    Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === texto)!;

  afterEach(() => http.verify());

  it('lista quién tiene qué y de qué talla', () => {
    const { el } = setup();
    expect(el.textContent).toContain('Juan Pérez');
    expect(el.textContent).toContain('Botas con puntera');
    expect(el.textContent).toContain('42');
  });

  it('la cantidad se lee como pares, no como dinero', () => {
    const { el } = setup([{ ...ENTREGA, quantity: '2.00' }]);
    const celdas = Array.from(el.querySelectorAll('tbody td')).map((c) => c.textContent?.trim());
    expect(celdas).toContain('2');
    expect(celdas).not.toContain('2.00');
  });

  it('avisa de quien nunca ha recibido nada', () => {
    const { el } = setup([ENTREGA], {
      pendientes: [{ employee: 6, employee_name: 'Ana Gómez', last_delivery: null, days_since: null }],
    });
    expect(el.textContent).toContain('A quién le toca');
    expect(el.textContent).toContain('Nunca ha recibido nada');
  });

  it('entregar a quien le toca abre el formulario con ese trabajador', () => {
    const { fixture, el } = setup([ENTREGA], {
      pendientes: [
        { employee: 6, employee_name: 'Ana Gómez', last_delivery: '2026-07-01', days_since: 157 },
      ],
    });
    expect(el.textContent).toContain('Hace 157 días');
    boton(el, 'Entregar').click();
    fixture.detectChanges();

    const select = el.querySelector('select[formControlName="employee"]') as HTMLSelectElement;
    expect(select.value).toContain('6');
  });

  it('exige el trabajador, qué se entregó y la fecha', () => {
    const { fixture, el } = setup();
    boton(el, 'Nueva entrega').click();
    fixture.detectChanges();
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();

    http.expectNone((r) => r.method === 'POST');
    // Dice **qué** falta, no que falta algo. La empresa de la prueba es de
    // Estados Unidos, así que las piezas vienen ya en inglés: se traducen una
    // a una antes de armar la frase, porque depende de qué falte.
    const aviso = el.querySelector('[role="alert"]')?.textContent ?? '';
    expect(aviso).toContain('the worker');
    expect(aviso).toContain('what was handed out');
  });

  it('al guardar vuelve a mirar a quién le toca', () => {
    const { fixture, el } = setup();
    boton(el, 'Nueva entrega').click();
    fixture.detectChanges();

    const escribir = (selector: string, valor: string) => {
      const campo = el.querySelector(selector) as HTMLInputElement | HTMLSelectElement;
      campo.value = valor;
      campo.dispatchEvent(new Event(campo instanceof HTMLSelectElement ? 'change' : 'input'));
    };
    escribir('select[formControlName="employee"]', '5');
    escribir('input[formControlName="item"]', 'Casco');
    fixture.detectChanges();
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));

    const req = http.expectOne({ url: '/api/ppe-deliveries/', method: 'POST' });
    expect(req.request.body).toMatchObject({ employee: 5, item: 'Casco' });
    req.flush(ENTREGA);

    http.expectOne((r) => r.url === '/api/ppe-deliveries/pending/').flush({ days: 120, workers: [] });
    http.expectOne((r) => r.url === '/api/ppe-deliveries/').flush(page([ENTREGA]));
    fixture.detectChanges();
  });

  it('al quitar una entrega avisa de que se borra la prueba', () => {
    const { fixture, el } = setup();
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true);
    boton(el, 'Quitar').click();

    // La empresa de la prueba es de Estados Unidos, así que la pregunta va en
    // inglés: el cuadro del navegador no lo traduce el DOM, lo traduce quien
    // lo escribe.
    expect(confirmar.mock.calls[0][0]).toContain('deletes the proof');
    http.expectOne({ url: '/api/ppe-deliveries/11/', method: 'DELETE' }).flush(null);
    http.expectOne((r) => r.url === '/api/ppe-deliveries/pending/').flush({ days: 120, workers: [] });
    http.expectOne((r) => r.url === '/api/ppe-deliveries/').flush(page([]));
    fixture.detectChanges();
  });

  it('el Supervisor también entrega: una entrega no tiene importes', () => {
    const { el } = setup([ENTREGA], { rol: 'Supervisor' });
    expect(boton(el, 'Nueva entrega')).toBeDefined();
  });
});
