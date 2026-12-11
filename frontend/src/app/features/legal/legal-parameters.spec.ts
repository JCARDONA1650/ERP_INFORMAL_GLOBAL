import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { LegalParameters } from '../../core/legal/legal.models';
import { tenantInterceptor } from '../../core/tenant/tenant.interceptor';
import { signInAs } from '../../core/testing/tenant-spec';
import { LegalParametersPage } from './legal-parameters';

const SCHEMA = [
  { path: 'smmlv', label: 'Salario mínimo mensual (SMMLV)', kind: 'money', group: 'Bases del año', help: '', required: true },
  { path: 'auxilio_transporte', label: 'Auxilio de transporte', kind: 'money', group: 'Bases del año', help: '', required: true },
  { path: 'arl.clase_v', label: 'ARL clase V', kind: 'percent', group: 'Riesgos', help: 'Construcción', required: true },
];

const RESPUESTA = (extra: Partial<LegalParameters> = {}): LegalParameters => ({
  country: 'CO',
  date: '2026-06-15',
  groups: ['Bases del año', 'Riesgos'],
  schema: SCHEMA as LegalParameters['schema'],
  values: { smmlv: '1423500', arl: { clase_v: '6.96' } },
  origin: { smmlv: 'oficial', arl: 'oficial' },
  official_set: { id: 1, name: 'Colombia 2026', effective_from: '2026-01-01', notes: '' },
  company_set: null,
  company_values: {},
  missing: ['auxilio_transporte'],
  ...extra,
});

describe('LegalParametersPage', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<LegalParametersPage>;
  let el: HTMLElement;

  const setup = (datos: LegalParameters = RESPUESTA()) => {
    TestBed.configureTestingModule({
      imports: [LegalParametersPage],
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([tenantInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    signInAs('RRHH');
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(LegalParametersPage);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/t/demo/legal/parameters/').flush(datos);
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
  };

  afterEach(() => http.verify());

  const campo = (path: string) => el.querySelector(`#${CSS.escape(path)}`) as HTMLInputElement;
  const bloque = (path: string) => campo(path).closest('.campo') as HTMLElement;
  const boton = (texto: string) =>
    Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.includes(texto)) as
      | HTMLButtonElement
      | undefined;
  const escribir = (path: string, valor: string) => {
    const input = campo(path);
    input.value = valor;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  };

  it('dibuja el formulario por grupos a partir del esquema del país', () => {
    setup();
    const titulos = Array.from(el.querySelectorAll('.grupo h2')).map((h) => h.textContent?.trim());
    expect(titulos).toEqual(['Bases del año', 'Riesgos']);
    expect(campo('smmlv').value).toBe('1423500');
    expect(campo('arl.clase_v').value).toBe('6.96');
  });

  it('dice de dónde sale cada valor', () => {
    setup(RESPUESTA({ company_values: { smmlv: '1500000' }, values: { smmlv: '1500000', arl: { clase_v: '6.96' } } }));
    expect(bloque('smmlv').textContent).toContain('Valor de la empresa');
    expect(bloque('arl.clase_v').textContent).toContain('heredado');
  });

  it('señala lo que falta para poder liquidar', () => {
    setup();
    expect(el.querySelector('.alert--warn')?.textContent).toContain('1 valor');
    expect(bloque('auxilio_transporte').classList.contains('campo--falta')).toBe(true);
    expect(bloque('smmlv').classList.contains('campo--falta')).toBe(false);
  });

  it('sin cambios no deja guardar', () => {
    setup();
    expect(boton('Guardar')?.disabled).toBe(true);
  });

  it('guarda solo lo que se cambió', () => {
    setup();
    escribir('auxilio_transporte', '200000');
    expect(boton('Guardar')?.textContent).toContain('1 cambio');

    boton('Guardar')?.click();
    const req = http.expectOne((r) => r.method === 'PUT');
    expect(req.request.body).toEqual({
      effective_from: '2026-01-01',
      values: { auxilio_transporte: '200000' },
    });
    req.flush({ saved: ['auxilio_transporte'], set: { id: 2, name: 'Demo 2026', effective_from: '2026-01-01', notes: '' } });
    http.expectOne((r) => r.method === 'GET').flush(RESPUESTA());
    fixture.detectChanges();
    expect(el.querySelector('.acciones__hecho')?.textContent).toContain('Guardado');
  });

  it('un valor mal escrito se marca en su campo y no se pierde el resto', () => {
    setup();
    escribir('smmlv', 'un millón');
    boton('Guardar')?.click();
    http.expectOne((r) => r.method === 'PUT').flush(
      { code: 'invalid_values', errors: { smmlv: 'Escribe un número.' } },
      { status: 400, statusText: 'Bad Request' },
    );
    fixture.detectChanges();

    expect(bloque('smmlv').textContent).toContain('Escribe un número.');
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('no se guardó ninguno');
    // El valor tecleado sigue ahí para corregirlo.
    expect(campo('smmlv').value).toBe('un millón');
  });

  it('se puede devolver un valor al oficial del país', () => {
    setup(RESPUESTA({ company_values: { smmlv: '1500000' }, values: { smmlv: '1500000', arl: { clase_v: '6.96' } } }));
    boton('volver al oficial')?.click();

    const req = http.expectOne((r) => r.method === 'DELETE');
    expect(req.request.params.get('path')).toBe('smmlv');
    req.flush({ reverted: 'smmlv' });
    http.expectOne((r) => r.method === 'GET').flush(RESPUESTA());
    fixture.detectChanges();
    expect(bloque('smmlv').textContent).toContain('heredado');
  });

  it('cambiar de año pide los valores de ese año y descarta lo tecleado', () => {
    setup();
    escribir('auxilio_transporte', '200000');

    const fecha = el.querySelector('input[type="date"]') as HTMLInputElement;
    fecha.value = '2027-06-15';
    fecha.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    const req = http.expectOne((r) => r.method === 'GET');
    expect(req.request.params.get('date')).toBe('2027-06-15');
    req.flush(RESPUESTA({ date: '2027-06-15' }));
    fixture.detectChanges();
    expect(boton('Guardar')?.disabled).toBe(true);
  });

  it('avisa si el país no tiene valores oficiales cargados', () => {
    setup(RESPUESTA({ official_set: null }));
    expect(el.querySelector('.sources')?.textContent).toContain('No hay valores oficiales');
  });
});
