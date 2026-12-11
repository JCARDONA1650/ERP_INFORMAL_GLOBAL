import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { Employee } from '../../core/employees/employees.service';
import { signInAs } from '../../core/testing/tenant-spec';
import { EmployeesPage } from './employees-page';

/** Los campos de nómina formal van vacíos: esta empresa de prueba es de EE. UU. */
const SIN_NOMINA_FORMAL = {
  contract_type: '' as const,
  monthly_salary: '0.00',
  integral_salary: false,
  arl_risk_class: '' as const,
  eps: '',
  afp: '',
  ccf: '',
  hire_date: null,
  termination_date: null,
};

const ANA: Employee = {
  id: 3, document_id: 'A-1', full_name: 'Ana Gomez', position: 'Oficial', pay_type: 'hourly',
  hourly_rate: '20.00', daily_rate: '0.00', currency: 'USD', active: true,
  ...SIN_NOMINA_FORMAL,
};
const page = (results: Employee[]) => ({ count: results.length, next: null, previous: null, results });

describe('EmployeesPage', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<EmployeesPage>;
  let el: HTMLElement;

  const listReq = () => http.expectOne((r) => r.url === '/api/employees/' && r.method === 'GET');
  const setup = () => {
    TestBed.configureTestingModule({
      imports: [EmployeesPage],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(EmployeesPage);
    fixture.detectChanges();
    listReq().flush(page([ANA]));
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
  };
  const btn = (text: string) =>
    Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === text) as HTMLButtonElement;
  const fill = (selector: string, value: string) => {
    const input = el.querySelector(selector) as HTMLInputElement;
    input.value = value;
    input.dispatchEvent(new Event('input'));
  };
  const submitForm = (selector: string) =>
    (el.querySelector(selector) as HTMLFormElement).dispatchEvent(new Event('submit'));

  afterEach(() => http.verify());

  it('lista trabajadores con tarifa vigente y estado', () => {
    setup();
    expect(el.textContent).toContain('Ana Gomez');
    expect(el.textContent).toContain('USD');
    expect(el.textContent).toContain('Activo');
  });

  it('crea un trabajador por hora con tarifa inicial', () => {
    setup();
    btn('Nuevo trabajador').click();
    fixture.detectChanges();
    fill('.employee-form input[formControlName="full_name"]', '  Carlos Diaz ');
    fill('.employee-form input[formControlName="initial_rate"]', '25.5');
    submitForm('.employee-form');
    const req = http.expectOne((r) => r.method === 'POST');
    expect(req.request.body).toMatchObject({
      full_name: 'Carlos Diaz', document_id: null, pay_type: 'hourly', currency: 'USD', initial_rate: '25.5',
    });
    expect(req.request.body.confirm_duplicate).toBeUndefined();
    req.flush({ ...ANA, id: 9, full_name: 'Carlos Diaz' });
    listReq().flush(page([ANA]));
  });

  it('nombre repetido: muestra coincidencias y solo crea tras confirmar', () => {
    setup();
    btn('Nuevo trabajador').click();
    fixture.detectChanges();
    fill('.employee-form input[formControlName="full_name"]', 'Ana Gomez');
    submitForm('.employee-form');
    http.expectOne((r) => r.method === 'POST').flush(
      { detail: 'Ya existe', similar: [{ id: 3, full_name: 'Ana Gomez', document_id: 'A-1' }] },
      { status: 409, statusText: 'Conflict' },
    );
    fixture.detectChanges();
    expect(el.querySelector('[role="alertdialog"]')?.textContent).toContain('A-1');

    btn('Es otra persona, crear de todos modos').click();
    const retry = http.expectOne((r) => r.method === 'POST');
    expect(retry.request.body.confirm_duplicate).toBe(true);
    retry.flush({ ...ANA, id: 10 });
    listReq().flush(page([ANA]));
  });

  it('edita sin enviar tarifa inicial y exige nombre', () => {
    setup();
    btn('Editar').click();
    fixture.detectChanges();
    fill('.employee-form input[formControlName="full_name"]', '');
    submitForm('.employee-form');
    fixture.detectChanges();
    http.expectNone((r) => r.method === 'PATCH');
    expect(el.querySelector('.employee-form [role="alert"]')?.textContent).toContain('nombre');

    fill('.employee-form input[formControlName="full_name"]', 'Ana G. Gomez');
    submitForm('.employee-form');
    const req = http.expectOne('/api/employees/3/');
    expect(req.request.method).toBe('PATCH');
    expect(req.request.body.initial_rate).toBeUndefined();
    req.flush({ ...ANA, full_name: 'Ana G. Gomez' });
    listReq().flush(page([ANA]));
  });

  it('desactiva y refleja el estado sin recargar', () => {
    setup();
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true);
    btn('Desactivar').click();
    expect(confirmar).toHaveBeenCalled();
    http.expectOne('/api/employees/3/deactivate/').flush({ ...ANA, active: false });
    fixture.detectChanges();
    expect(el.textContent).toContain('Inactivo');
    expect(btn('Activar')).toBeDefined();
  });

  it('si no se confirma, no desactiva a nadie', () => {
    setup();
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    btn('Desactivar').click();
    http.expectNone('/api/employees/3/deactivate/');
  });

  it('muestra el historial y agrega una tarifa con vigencia', () => {
    setup();
    btn('Tarifas').click();
    http.expectOne('/api/employees/3/rates/').flush([{ id: 1, rate: '20.00', effective_from: '2026-01-01', created_at: '' }]);
    fixture.detectChanges();
    expect(el.querySelector('[aria-label="Tarifas"]')?.textContent).toContain('01/01/2026');

    fill('.rate-form input[formControlName="rate"]', '30');
    fill('.rate-form input[formControlName="effective_from"]', '2026-11-05');
    submitForm('.rate-form');
    const req = http.expectOne((r) => r.method === 'POST');
    expect(req.request.body).toEqual({ rate: '30', effective_from: '2026-11-05' });
    req.flush({ id: 2, rate: '30.00', effective_from: '2026-11-05', created_at: '' });
    http.expectOne((r) => r.method === 'GET' && r.url === '/api/employees/3/rates/').flush([]);
    listReq().flush(page([{ ...ANA, hourly_rate: '30.00' }]));
  });

  it('no envía una tarifa inválida', () => {
    setup();
    btn('Tarifas').click();
    http.expectOne('/api/employees/3/rates/').flush([]);
    fixture.detectChanges();
    submitForm('.rate-form');
    fixture.detectChanges();
    http.expectNone((r) => r.method === 'POST');
    expect(el.querySelector('[aria-label="Tarifas"] [role="alert"]')?.textContent).toContain('tarifa');
  });
});

describe('EmployeesPage · salario por debajo del mínimo (Colombia)', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<EmployeesPage>;
  let el: HTMLElement;

  const CARLOS: Employee = {
    id: 7, document_id: 'CC-1', full_name: 'Carlos Mejía', position: 'Oficial', pay_type: 'monthly',
    hourly_rate: '0.00', daily_rate: '0.00', currency: 'COP', active: true,
    contract_type: 'indefinido', monthly_salary: '1750905.00', integral_salary: false,
    arl_risk_class: 'v', eps: '', afp: '', ccf: '', hire_date: null, termination_date: null,
  };

  const setup = () => {
    TestBed.configureTestingModule({
      imports: [EmployeesPage],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    signInAs('Administrador', 'demo', 'CO');
    fixture = TestBed.createComponent(EmployeesPage);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/employees/' && r.method === 'GET')
      .flush({ count: 1, next: null, previous: null, results: [CARLOS] });
    http.expectOne((r) => r.url.startsWith('/api/legal/parameters/'))
      .flush({ values: { smmlv: '1750905' } });
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
  };

  const escribirSalario = (valor: string) => {
    const input = el.querySelector('input[formControlName="monthly_salary"]') as HTMLInputElement;
    input.value = valor;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  };

  afterEach(() => http.verify());

  it('a quien cobra por mes no lo lista como «Por día · COP 0»', () => {
    setup();
    const fila = el.querySelector('tbody tr') as HTMLElement;
    // Carlos es `monthly` con 1.750.905: la tabla solo conocía hora y día, y
    // le ponía una cifra falsa sobre su nómina.
    expect(fila.textContent).toContain('Mensual');
    expect(fila.textContent).not.toContain('/ día');
    // `Intl` separa la moneda del número con un espacio duro.
    expect(fila.textContent?.replace(/ /g, ' ')).toContain('COP 1.750.905 / mes');
  });

  it('avisa al bajar el salario del mínimo, y deja guardar igual', () => {
    setup();
    (Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === 'Editar') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(el.textContent).not.toContain('Por debajo del salario mínimo');

    escribirSalario('1500000');
    expect(el.querySelector('.alert--warn')?.textContent).toContain('Por debajo del salario mínimo');
    // Avisa, no bloquea: el tiempo parcial es legal.
    const guardar = Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === 'Guardar') as HTMLButtonElement;
    expect(guardar.disabled).toBe(false);

    escribirSalario('1750905');
    expect(el.querySelector('.alert--warn')).toBeNull();
  });

  it('no compara contra el mínimo al aprendiz', () => {
    setup();
    (Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === 'Editar') as HTMLButtonElement).click();
    fixture.detectChanges();
    escribirSalario('1000000');
    expect(el.querySelector('.alert--warn')).not.toBeNull();

    const tipo = el.querySelector('select[formControlName="contract_type"]') as HTMLSelectElement;
    tipo.value = 'aprendiz';
    tipo.dispatchEvent(new Event('change'));
    escribirSalario('1000000');
    expect(el.querySelector('.alert--warn')).toBeNull();
  });

  it('al integral lo mide contra su propio mínimo: 13 SMMLV', () => {
    setup();
    (Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === 'Editar') as HTMLButtonElement).click();
    fixture.detectChanges();

    const integral = el.querySelector('input[formControlName="integral_salary"]') as HTMLInputElement;
    integral.click();
    escribirSalario('1500000');
    // 1.500.000 no es un salario alto porque diga «integral»: es un contrato
    // inválido, y se liquidaría sin prima ni cesantías.
    const aviso = el.querySelector('.alert--warn')?.textContent ?? '';
    expect(aviso).toContain('mínimo del salario integral');
    expect(aviso).toContain('13');

    // 13 × 1.750.905 = 22.761.765: justo en el piso, ya no avisa.
    escribirSalario('22761765');
    expect(el.querySelector('.alert--warn')).toBeNull();
  });
});
