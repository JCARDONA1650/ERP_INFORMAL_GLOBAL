import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { signInAs } from '../../core/testing/tenant-spec';
import { PeriodList } from './period-list';

const page = (results: unknown[]) => ({ count: results.length, next: null, previous: null, results });
const PERIOD = {
  id: 4, start_date: '2026-11-02', end_date: '2026-11-08', project: null, project_name: null,
  regime: 'informal', status: 'OPEN', created_at: '', closed_at: null, closed_by: null,
  posts_expense: null, charges_finance: true, is_benefit_settlement: false,
};

describe('PeriodList', () => {
  let http: HttpTestingController;

  const setup = (regimes: string[] = ['informal']) => {
    TestBed.configureTestingModule({
      imports: [PeriodList],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    signInAs('Administrador');
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(PeriodList);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/projects/').flush(page([]));
    // El selector de modo de liquidación muestra lo que incluye el plan.
    http.expectOne((r) => r.url === '/api/billing/status/').flush({
      has_plan: true,
      company: 'demo',
      plan: { code: 'us-pro', name: 'US Pro', description: '', regimes, features: {} },
      limits: [],
    });
    http.expectOne((r) => r.url === '/api/payroll/periods/').flush(page([PERIOD]));
    fixture.detectChanges();
    return { fixture, el: fixture.nativeElement as HTMLElement };
  };

  afterEach(() => http.verify());

  it('lista los periodos con su estado', () => {
    const { el } = setup();
    expect(el.querySelectorAll('tbody tr').length).toBe(1);
    expect(el.textContent).toContain('Abierto');
    expect(el.textContent).toContain('Todos');
  });

  it('filtrar por mes pide los periodos de ese mes desde la primera página', () => {
    const { fixture, el } = setup();
    const month = el.querySelector('input[type="month"]') as HTMLInputElement;
    month.value = '2026-11'; month.dispatchEvent(new Event('input')); month.dispatchEvent(new Event('change'));
    const req = http.expectOne((r) => r.url === '/api/payroll/periods/');
    expect(req.request.params.get('month')).toBe('2026-11');
    expect(req.request.params.has('page')).toBe(false);
    req.flush(page([PERIOD]));
    fixture.detectChanges();
  });

  it('exige ambas fechas antes de crear', () => {
    const { fixture, el } = setup();
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    http.expectNone((r) => r.method === 'POST');
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('fecha');
  });

  it('crea el periodo y navega a su detalle', () => {
    const { fixture, el } = setup();
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const [from, to] = Array.from(el.querySelectorAll('input[type="date"]')) as HTMLInputElement[];
    from.value = '2026-11-09'; from.dispatchEvent(new Event('input'));
    to.value = '2026-11-15'; to.dispatchEvent(new Event('input'));
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    const req = http.expectOne((r) => r.method === 'POST');
    expect(req.request.body).toEqual({
      start_date: '2026-11-09',
      end_date: '2026-11-15',
      project: null,
      regime: 'informal',
      // Nulo mientras nadie pida lo contrario: decide el régimen en el servidor.
      posts_expense: null,
    });
    req.flush({ ...PERIOD, id: 8 });
    fixture.detectChanges();
    expect(navigate).toHaveBeenCalledWith(['/', 'demo', 'nomina', 8]);
  });

  it('el selector de modo solo aparece si el plan incluye más de uno', () => {
    const solo = setup();
    expect(solo.el.querySelector('select[formcontrolname="regime"]')).toBeNull();
  });

  it('con varios modos se pueden elegir y se envía el escogido', () => {
    const { fixture, el } = setup(['informal', 'us_hourly']);
    // Sin esto la navegación al detalle se resuelve de verdad contra un router
    // sin rutas y deja una promesa rechazada colgando al final de la suite.
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const selector = el.querySelector('select[formcontrolname="regime"]') as HTMLSelectElement;
    expect(Array.from(selector.options).map((o) => o.value)).toEqual(['informal', 'us_hourly']);

    selector.value = 'us_hourly';
    selector.dispatchEvent(new Event('change'));
    const [from, to] = Array.from(el.querySelectorAll('input[type="date"]')) as HTMLInputElement[];
    from.value = '2026-11-09'; from.dispatchEvent(new Event('input'));
    to.value = '2026-11-15'; to.dispatchEvent(new Event('input'));
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));

    const req = http.expectOne((r) => r.method === 'POST');
    expect(req.request.body.regime).toBe('us_hourly');
    req.flush({ ...PERIOD, id: 9, regime: 'us_hourly' });
    fixture.detectChanges();
  });

  it('al elegir una prestación propone su rango y avisa de Finanzas', () => {
    const { fixture, el } = setup(['informal', 'co_prima']);
    const selector = el.querySelector('select[formcontrolname="regime"]') as HTMLSelectElement;
    selector.value = 'co_prima';
    selector.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    const [from, to] = Array.from(el.querySelectorAll('input[type="date"]')) as HTMLInputElement[];
    const anio = new Date().getFullYear();
    // Un semestre entero, el que corresponda a hoy.
    expect([`${anio}-01-01`, `${anio}-07-01`]).toContain(from.value);
    expect([`${anio}-06-30`, `${anio}-12-31`]).toContain(to.value);
    expect(el.textContent).toContain('no se vuelve a cargar a Finanzas');
  });

  it('solo manda posts_expense cuando se pide cargarlo igualmente', () => {
    const { fixture, el } = setup(['informal', 'co_prima']);
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const selector = el.querySelector('select[formcontrolname="regime"]') as HTMLSelectElement;
    selector.value = 'co_prima';
    selector.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    const casilla = el.querySelector('input[type="checkbox"]') as HTMLInputElement;
    casilla.click();
    fixture.detectChanges();
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));

    const req = http.expectOne((r) => r.method === 'POST');
    expect(req.request.body.posts_expense).toBe(true);
    req.flush({ ...PERIOD, id: 12, regime: 'co_prima' });
    fixture.detectChanges();
  });

  it('no pisa las fechas tecleadas al cambiar de modo, y ofrece el rango', () => {
    const { fixture, el } = setup(['informal', 'co_cesantias']);
    const [from, to] = Array.from(el.querySelectorAll('input[type="date"]')) as HTMLInputElement[];
    from.value = '2026-07-01'; from.dispatchEvent(new Event('input'));
    to.value = '2026-12-31'; to.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    const selector = el.querySelector('select[formcontrolname="regime"]') as HTMLSelectElement;
    selector.value = 'co_cesantias';
    selector.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    // Lo tecleado manda: antes se creaba un periodo de todo el año sin avisar.
    expect(from.value).toBe('2026-07-01');
    expect(to.value).toBe('2026-12-31');
    expect(el.textContent).toContain('se respetan las fechas que escribiste');

    const usar = Array.from(el.querySelectorAll('button')).find(
      (b) => b.textContent?.trim() === 'Usar el rango habitual',
    ) as HTMLButtonElement;
    usar.click();
    fixture.detectChanges();
    const anio = new Date().getFullYear();
    expect(from.value).toBe(`${anio}-01-01`);
  });

  it('el Administrador puede borrar un periodo abierto', () => {
    const { fixture, el } = setup();
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    const borrar = Array.from(el.querySelectorAll('button')).find(
      (b) => b.textContent?.trim() === 'Borrar',
    ) as HTMLButtonElement;
    borrar.click();
    const req = http.expectOne((r) => r.method === 'DELETE' && r.url === '/api/payroll/periods/4/');
    req.flush(null, { status: 204, statusText: 'No Content' });
    http.expectOne((r) => r.url === '/api/payroll/periods/').flush(page([]));
    fixture.detectChanges();
    expect(el.textContent).toContain('No hay periodos');
  });

  it('un periodo cerrado no ofrece borrarlo', () => {
    TestBed.configureTestingModule({
      imports: [PeriodList],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    signInAs('Administrador');
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(PeriodList);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/projects/').flush(page([]));
    http.expectOne((r) => r.url === '/api/billing/status/').flush({
      has_plan: true, company: 'demo',
      plan: { code: 'p', name: 'P', description: '', regimes: ['informal'], features: {} },
      limits: [],
    });
    http.expectOne((r) => r.url === '/api/payroll/periods/')
      .flush(page([{ ...PERIOD, status: 'CLOSED' }]));
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    // Es el soporte de lo que se pagó: no hay botón que lo borre.
    expect(
      Array.from(el.querySelectorAll('button')).some((b) => b.textContent?.trim() === 'Borrar'),
    ).toBe(false);
  });

  it('muestra el error del servidor al duplicar un periodo', () => {
    const { fixture, el } = setup();
    const [from, to] = Array.from(el.querySelectorAll('input[type="date"]')) as HTMLInputElement[];
    from.value = '2026-11-02'; from.dispatchEvent(new Event('input'));
    to.value = '2026-11-08'; to.dispatchEvent(new Event('input'));
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    http.expectOne((r) => r.method === 'POST')
      .flush({ __all__: ['Ya existe un periodo para ese rango.'] }, { status: 400, statusText: 'Bad Request' });
    fixture.detectChanges();
    expect(el.textContent).toContain('Ya existe un periodo');
  });
});
