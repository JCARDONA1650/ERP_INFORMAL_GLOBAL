import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { signInAs } from '../../core/testing/tenant-spec';
import { PurchasesDashboard } from './purchases-dashboard';

const TABLERO = {
  currency: 'USD',
  from: null,
  to: null,
  by_month: {
    kinds: [
      { value: 'material', label: 'Material de obra' },
      { value: 'ppe', label: 'Dotación y EPP' },
      { value: 'tool', label: 'Herramienta menor' },
      { value: 'equipment', label: 'Maquinaria y equipo' },
    ],
    months: [
      {
        month: '2026-11-01',
        total: '900.00',
        by_kind: { material: '900.00', ppe: '0', tool: '0', equipment: '0' },
      },
      {
        month: '2026-12-01',
        total: '7000.00',
        by_kind: { material: '0', ppe: '0', tool: '0', equipment: '7000.00' },
      },
    ],
  },
  by_project: [
    {
      project: 1, project_name: 'Torre Chapinero', purchases: '7900.00',
      contract: '100000.00', pct: '7.9',
    },
    {
      project: 2, project_name: 'Mantenimiento', purchases: '0', contract: '0', pct: null,
    },
  ],
  top_suppliers: [
    { supplier: 7, supplier_name: 'El Tornillo', total: '7900.00', purchases: 2 },
    { supplier: 8, supplier_name: 'Distribuciones', total: '1200.00', purchases: 1 },
  ],
  documents: {
    formal: '900.00', informal: '7000.00', total: '7900.00', formal_pct: '11.4',
    purchases: { formal: 1, informal: 1 },
  },
  assets: {
    in_use: 2, owned: 1, rented: 1, owned_cost: '68500.00',
    due: [
      {
        asset: 3, asset_name: 'Backhoe loader', type: 'tax_filing',
        type_display: 'Declaración de bienes', due_on: '2026-11-30', days_left: -5,
      },
    ],
  },
};

describe('PurchasesDashboard', () => {
  let http: HttpTestingController;

  const setup = (datos: object = TABLERO) => {
    TestBed.configureTestingModule({
      imports: [PurchasesDashboard],
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    signInAs('Administrador');
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(PurchasesDashboard);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/purchases/overview/').flush(datos);
    fixture.detectChanges();
    return { fixture, el: fixture.nativeElement as HTMLElement };
  };

  afterEach(() => http.verify());

  it('apila una barra por clase en cada mes', () => {
    const { el } = setup();
    // Dos meses, una clase con importe en cada uno: dos rectángulos.
    expect(el.querySelectorAll('svg.grafica rect').length).toBe(2);
    expect(el.textContent).toContain('Gasto por mes y clase');
  });

  it('compara lo comprado con lo contratado', () => {
    const { el } = setup();
    expect(el.textContent).toContain('Torre Chapinero');
    expect(el.textContent).toContain('7.9 % de');
    // La empresa de la prueba es de Estados Unidos: dólares con decimales.
    expect(el.textContent).toContain('7,900.00');
  });

  it('una obra sin contrato no muestra un porcentaje inventado', () => {
    const { el } = setup();
    expect(el.textContent).toContain('Sin contrato');
  });

  it('el proveedor que más pesa llena la barra', () => {
    const { el } = setup();
    const barras = el.querySelectorAll('.barras__valor');
    expect((barras[2] as HTMLElement).style.width).toBe('100%');
  });

  it('dice qué parte del gasto tiene factura', () => {
    const { el } = setup();
    // Intl mete un espacio duro entre la moneda y la cifra: se normaliza.
    const texto = (el.textContent ?? '').replace(/ /g, ' ');
    expect(texto).toContain('Con factura: USD 900.00');
    expect(texto).toContain('Con recibo: USD 7,000.00');
  });

  it('el porcentaje con factura se ve, no solo se oye', () => {
    const { el } = setup();
    const grande = el.querySelector('.cifra-grande')?.textContent ?? '';
    expect(grande).toContain('11.4 %');
    expect(grande).toContain('del gasto tiene factura');
  });

  it('el número suelto del proveedor dice de qué es', () => {
    const { el } = setup();
    // La empresa de la prueba es de Estados Unidos: la etiqueta se arma en TS
    // y por eso viene ya traducida, singular y plural incluidos.
    expect(el.textContent).toContain('2 purchases');
    expect(el.textContent).toContain('1 purchase');
  });

  it('una obra sin compras lo dice, en vez de enseñar un cero', () => {
    const { el } = setup();
    expect(el.textContent).toContain('Sin compras');
  });

  it('un vencimiento pasado se marca como vencido', () => {
    const { el } = setup();
    expect(el.textContent).toContain('Vencido hace 5 días');
  });

  it('sin compras no dibuja una gráfica vacía', () => {
    const { el } = setup({
      ...TABLERO,
      by_month: { kinds: TABLERO.by_month.kinds, months: [] },
      documents: { ...TABLERO.documents, formal_pct: null },
    });
    expect(el.querySelector('svg.grafica')).toBeNull();
    expect(el.textContent).toContain('No hay compras en este rango.');
  });

  it('filtrar por fecha vuelve a preguntar', () => {
    const { fixture, el } = setup();
    const desde = el.querySelector('input[type="date"]') as HTMLInputElement;
    desde.value = '2026-12-01';
    desde.dispatchEvent(new Event('input'));
    desde.dispatchEvent(new Event('change'));

    const req = http.expectOne((r) => r.url === '/api/purchases/overview/');
    expect(req.request.params.get('from')).toBe('2026-12-01');
    req.flush(TABLERO);
    fixture.detectChanges();
  });
});
