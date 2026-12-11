import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { Role } from '../../core/auth/auth.models';
import { signInAs } from '../../core/testing/tenant-spec';
import { AssetsPage } from './assets-page';

const page = (results: unknown[]) => ({ count: results.length, next: null, previous: null, results });

const OBRA = { id: 1, name: 'Torre Chapinero', slug: 'torre', active: true };
const PROVEEDOR = {
  id: 7, tax_id: '900123456', name: 'El Tornillo', contact_name: '', phone: '',
  email: '', city: '', notes: '', active: true, purchases: 2,
};

// La empresa de la prueba es de Estados Unidos: pide la DR-405, no el RUNT.
const ESQUEMA = {
  country: 'US',
  groups: ['Propiedad', 'Declaración DR-405'],
  schema: [
    { key: 'bill_of_sale', label: 'Bill of sale', kind: 'text', group: 'Propiedad', help: '' },
    { key: 'titled', label: '¿Lleva título y placa?', kind: 'boolean', group: 'Propiedad', help: '' },
    { key: 'dr405_county', label: 'Condado de la DR-405', kind: 'text', group: 'Declaración DR-405', help: '' },
  ],
  acquisitions: [
    { value: 'cash', label: 'Contado' },
    { value: 'rental', label: 'Alquiler' },
  ],
  statuses: [
    { value: 'active', label: 'Activa' },
    { value: 'retired', label: 'Dada de baja' },
  ],
  event_types: [
    { value: 'maintenance', label: 'Mantenimiento' },
    { value: 'instalment', label: 'Cuota' },
    { value: 'hourmeter', label: 'Lectura del horómetro' },
  ],
  supervisor_event_types: ['hourmeter', 'maintenance'],
};

const MAQUINA = {
  id: 11, name: 'Retroexcavadora', brand: 'Caterpillar', model: '420F', year: 2019,
  serial: 'CAT420F-0099', engine_serial: '', acquisition: 'cash',
  acquisition_display: 'Contado', purchase: null, supplier: 7, supplier_name: 'El Tornillo',
  cost: '320000.00', currency: 'USD', bought_on: '2026-01-10', in_service_on: null,
  useful_life_months: null, project: 1, project_name: 'Torre Chapinero', hourmeter: 1200,
  status: 'active', status_display: 'Activa', is_owned: true, notes: '',
  country_data: {}, next_due: null, created_at: '',
};

describe('AssetsPage', () => {
  let http: HttpTestingController;

  const setup = (
    equipos: unknown[] = [MAQUINA],
    { rol = 'Administrador' as Role, avisos = [] as unknown[] } = {},
  ) => {
    TestBed.configureTestingModule({
      imports: [AssetsPage],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    signInAs(rol);
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(AssetsPage);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/assets/schema/').flush(ESQUEMA);
    http.expectOne((r) => r.url === '/api/projects/').flush(page([OBRA]));
    if (rol === 'Administrador') {
      http.expectOne((r) => r.url === '/api/suppliers/').flush(page([PROVEEDOR]));
    }
    http.expectOne((r) => r.url === '/api/assets/alerts/').flush(avisos);
    http.expectOne((r) => r.url === '/api/assets/').flush(page(equipos));
    fixture.detectChanges();
    return { fixture, el: fixture.nativeElement as HTMLElement };
  };

  const boton = (el: HTMLElement, texto: string) =>
    Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === texto)!;

  /** Los campos del país se dibujan con `[formControlName]`: no hay atributo
   *  por el que buscarlos, así que se busca por la etiqueta, como el usuario. */
  const campoPais = (el: HTMLElement, etiqueta: string) =>
    Array.from(el.querySelectorAll('fieldset.pais label'))
      .find((l) => l.textContent?.includes(etiqueta))!
      .querySelector('input') as HTMLInputElement;

  afterEach(() => http.verify());

  it('lista los equipos con su obra y su horómetro', () => {
    const { el } = setup();
    expect(el.textContent).toContain('Retroexcavadora');
    expect(el.textContent).toContain('CAT420F-0099');
    // Con separador de miles: son horas de máquina y se leen de un vistazo.
    expect(el.textContent).toContain('1,200 h');
  });

  it('el Administrador ve lo que costó', () => {
    const { el } = setup();
    expect(el.textContent).toContain('320,000.00');
  });

  it('el Supervisor no ve ninguna columna de dinero', () => {
    // El servidor no manda `cost` cuando pregunta un Supervisor: la pantalla
    // tampoco deja el hueco de la columna.
    const { id, cost, ...sinCosto } = MAQUINA;
    const { el } = setup([{ id, ...sinCosto }], { rol: 'Supervisor' });
    expect(el.textContent).not.toContain('Costo');
    expect(el.textContent).not.toContain('320,000.00');
    expect(boton(el, 'Nuevo equipo')).toBeUndefined();
  });

  it('una máquina alquilada no vale «cero»', () => {
    const { el } = setup([
      { ...MAQUINA, acquisition: 'rental', acquisition_display: 'Alquiler', is_owned: false, cost: '0.00' },
    ]);
    expect(el.textContent).toContain('Se paga cada mes');
    expect(el.textContent).not.toContain('$0.00');
  });

  it('el formulario pide lo que pide el país, no veinte casillas vacías', () => {
    const { fixture, el } = setup();
    boton(el, 'Nuevo equipo').click();
    fixture.detectChanges();

    expect(el.textContent).toContain('Condado de la DR-405');
    expect(el.textContent).not.toContain('RUNT');
    expect(el.querySelectorAll('fieldset.pais').length).toBe(2);
  });

  it('una máquina sin nombre no se guarda', () => {
    const { fixture, el } = setup();
    boton(el, 'Nuevo equipo').click();
    fixture.detectChanges();
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();

    http.expectNone((r) => r.method === 'POST');
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('nombre');
  });

  it('solo se mandan los datos del país que se escribieron', () => {
    const { fixture, el } = setup();
    boton(el, 'Nuevo equipo').click();
    fixture.detectChanges();

    const escribir = (selector: string, valor: string) => {
      const campo = el.querySelector(selector) as HTMLInputElement;
      campo.value = valor;
      campo.dispatchEvent(new Event('input'));
    };
    escribir('input[formControlName="name"]', 'Minicargador');
    const condado = campoPais(el, 'Condado de la DR-405');
    condado.value = 'Miami-Dade';
    condado.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));

    const req = http.expectOne({ url: '/api/assets/', method: 'POST' });
    expect(req.request.body.country_data).toEqual({ dr405_county: 'Miami-Dade' });
    req.flush(MAQUINA);
    http.expectOne((r) => r.url === '/api/assets/').flush(page([MAQUINA]));
    fixture.detectChanges();
  });

  it('un vencimiento pasado se avisa como vencido', () => {
    const { el } = setup([MAQUINA], {
      avisos: [
        {
          asset: 11, asset_name: 'Retroexcavadora', type: 'insurance',
          type_display: 'Póliza de seguro', due_on: '2026-11-30', days_left: -5,
        },
      ],
    });
    expect(el.textContent).toContain('Vencido hace 5 días');
  });

  it('el Supervisor solo puede anotar lo que vio', () => {
    const { id, cost, ...sinCosto } = MAQUINA;
    const { fixture, el } = setup([{ id, ...sinCosto }], { rol: 'Supervisor' });
    boton(el, 'Historia').click();
    http.expectOne((r) => r.url === '/api/assets/11/events/').flush([]);
    fixture.detectChanges();

    const tipos = Array.from(
      el.querySelectorAll('select[formControlName="type"] option'),
    ).map((o) => o.textContent?.trim());
    expect(tipos).toEqual(['Mantenimiento', 'Lectura del horómetro']);
    expect(el.querySelector('input[formControlName="cost"]')).toBeNull();
  });

  it('anotar una cuota manda su costo y recarga los avisos', () => {
    const { fixture, el } = setup();
    boton(el, 'Historia').click();
    http.expectOne((r) => r.url === '/api/assets/11/events/').flush([]);
    fixture.detectChanges();

    const escribir = (selector: string, valor: string) => {
      const campo = el.querySelector(selector) as HTMLInputElement | HTMLSelectElement;
      campo.value = valor;
      campo.dispatchEvent(new Event(campo instanceof HTMLSelectElement ? 'change' : 'input'));
    };
    escribir('select[formControlName="type"]', 'instalment');
    escribir('input[formControlName="date"]', '2027-01-15');
    escribir('input[formControlName="cost"]', '8500');
    fixture.detectChanges();

    const forms = el.querySelectorAll('form');
    forms[forms.length - 1].dispatchEvent(new Event('submit'));

    const req = http.expectOne({ url: '/api/assets/11/events/', method: 'POST' });
    expect(req.request.body).toMatchObject({ type: 'instalment', cost: '8500' });
    req.flush({ id: 1, type: 'instalment', type_display: 'Cuota', date: '2027-01-15' });

    http.expectOne((r) => r.url === '/api/assets/11/events/').flush([]);
    http.expectOne((r) => r.url === '/api/assets/alerts/').flush([]);
    http.expectOne((r) => r.url === '/api/assets/').flush(page([MAQUINA]));
    fixture.detectChanges();
  });
});
