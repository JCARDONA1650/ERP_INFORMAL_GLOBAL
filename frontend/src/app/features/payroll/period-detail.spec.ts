import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { Role } from '../../core/auth/auth.models';
import { AuthService } from '../../core/auth/auth.service';
import { PeriodDetail } from './period-detail';
import { signInAs } from '../../core/testing/tenant-spec';

const CONCEPT = {
  id: 1, code: 'regular_hours', name: 'Horas ordinarias', kind: 'earning',
  quantity: '7.0000', rate: '20.00', amount: '140.00', detail: '',
};
const LINE = {
  id: 11, employee: { id: 1, full_name: 'Ana Gomez', document_id: null },
  minutes: 420, hours: '07:00', days: 1, hourly_rate: '20.00', currency: 'USD',
  base_amount: '140.00', adjustment: '0.00', notes: '', total: '140.00',
  earnings_amount: '140.00', deductions_amount: '0.00', employer_amount: '0.00',
  provisions_amount: '0.00', employer_cost: '140.00',
  warnings: [], concepts: [CONCEPT],
};
const PERIOD = {
  id: 4, start_date: '2026-11-02', end_date: '2026-11-08', project: null, project_name: null,
  regime: 'informal', status: 'OPEN', created_at: '', closed_at: null, closed_by: null,
  posts_expense: null, charges_finance: true, is_benefit_settlement: false,
  lines: [LINE], totals: { USD: '140.00' },
};

describe('PeriodDetail', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<PeriodDetail>;
  let el: HTMLElement;

  const setup = (roles: Role[], period: object = PERIOD) => {
    localStorage.clear();
    TestBed.configureTestingModule({
      imports: [PeriodDetail],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    signInAs(roles[0] ?? null);
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(PeriodDetail);
    fixture.componentRef.setInput('id', '4');
    fixture.detectChanges();
    http.expectOne('/api/payroll/periods/4/').flush(period);
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
  };

  const buttonByText = (text: string) =>
    Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.includes(text)) as HTMLButtonElement | undefined;

  /**
   * El botón de una fila de la tabla. Hace falta porque `buttonByText` busca
   * por `includes` y «Desprendibles (.zip)», que está en la cabecera, contiene
   * «Desprendible», que es el de la fila.
   */
  const rowButtonByText = (text: string) =>
    Array.from(el.querySelectorAll('tbody button')).find(
      (b) => b.textContent?.trim() === text,
    ) as HTMLButtonElement | undefined;

  /**
   * Lo que el navegador habría guardado. Con `vi.spyOn` y no parcheando el
   * prototipo a mano: si la prueba falla a mitad, `restoreAllMocks` lo deja
   * como estaba. Un parche a mano se queda puesto y tumba las demás pruebas
   * de la corrida, que fue justo lo que pasó.
   */
  const descargas = (): string[] => {
    const saved: string[] = [];
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:descarga');
    vi.spyOn(URL, 'revokeObjectURL').mockReturnValue(undefined);
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      saved.push(this.download);
    });
    return saved;
  };

  afterEach(() => {
    http.verify();
    vi.restoreAllMocks();
  });

  it('muestra líneas y totales por moneda', () => {
    setup(['RRHH']);
    expect(el.textContent).toContain('Ana Gomez');
    expect(el.textContent).toContain('07:00');
    expect(el.textContent).toContain('Total a pagar (USD)');
  });

  it('RRHH no ve el botón de cerrar; Administrador sí', () => {
    setup(['RRHH']);
    expect(buttonByText('Cerrar periodo')).toBeUndefined();
    TestBed.resetTestingModule();
    setup(['Administrador']);
    expect(buttonByText('Cerrar periodo')).toBeDefined();
  });

  it('recalcula y actualiza la tabla', () => {
    setup(['RRHH']);
    buttonByText('Recalcular')!.click();
    const req = http.expectOne('/api/payroll/periods/4/recalculate/');
    req.flush({ ...PERIOD, lines: [], totals: {} });
    fixture.detectChanges();
    expect(el.textContent).toContain('Sin líneas');
  });

  it('baja el desprendible de un trabajador, no el de todos', () => {
    setup(['RRHH']);
    const saved = descargas();

    rowButtonByText('Desprendible')!.click();
    const req = http.expectOne('/api/reports/payslip/11/');
    expect(req.request.responseType).toBe('blob');
    req.flush(new Blob(['%PDF'], { type: 'application/pdf' }));
    fixture.detectChanges();

    // Empresa de Estados Unidos: el nombre del archivo va en inglés; el de la
    // persona, no, porque no es idioma.
    expect(saved).toEqual(['payslip_Ana Gomez.pdf']);
  });

  it('baja la nómina entera y los desprendibles en zip, cada uno por su lado', () => {
    setup(['RRHH']);
    const saved = descargas();

    buttonByText('Nómina (PDF)')!.click();
    http.expectOne('/api/reports/payroll/4/pdf/').flush(new Blob(['%PDF']));
    fixture.detectChanges();

    buttonByText('Desprendibles (.zip)')!.click();
    http.expectOne('/api/reports/payslips/4/').flush(new Blob(['PK']));
    fixture.detectChanges();

    expect(saved).toEqual(['payroll_4.pdf', 'payslips_2026-11-02_2026-11-08.zip']);
  });

  it('sin líneas no ofrece el zip: no hay desprendibles que repartir', () => {
    setup(['RRHH'], { ...PERIOD, lines: [], totals: {} });
    expect(buttonByText('Desprendibles (.zip)')).toBeUndefined();
    expect(buttonByText('Nómina (PDF)')).toBeDefined();
  });

  it('el cierre pide confirmación explícita y no cierra al cancelar', () => {
    setup(['Administrador']);
    buttonByText('Cerrar periodo')!.click();
    fixture.detectChanges();
    expect(el.textContent).toContain('gasto «Nómina» en Finanzas');
    http.expectNone('/api/payroll/periods/4/close/');
    buttonByText('Cancelar')!.click();
    fixture.detectChanges();
    expect(el.querySelector('[role="alertdialog"]')).toBeNull();
  });

  it('cierra tras confirmar y oculta las acciones del periodo cerrado', () => {
    setup(['Administrador']);
    buttonByText('Cerrar periodo')!.click();
    fixture.detectChanges();
    buttonByText('Sí, cerrar')!.click();
    http.expectOne('/api/payroll/periods/4/close/').flush({
      ...PERIOD, status: 'CLOSED', closed_by: 'adm', closed_at: '2026-11-09T12:00:00Z',
    });
    fixture.detectChanges();
    expect(el.textContent).toContain('Cerrado');
    expect(buttonByText('Recalcular')).toBeUndefined();
    expect(buttonByText('Ajustar')).toBeUndefined();
  });

  it('solo el Administrador reabre un periodo cerrado, con confirmación', () => {
    const closed = { ...PERIOD, status: 'CLOSED', closed_by: 'adm', closed_at: '2026-11-09T12:00:00Z' };
    setup(['RRHH'], closed);
    expect(buttonByText('Reabrir')).toBeUndefined();
    TestBed.resetTestingModule();
    setup(['Administrador'], closed);
    buttonByText('Reabrir periodo')!.click();
    fixture.detectChanges();
    http.expectNone('/api/payroll/periods/4/reopen/');
    buttonByText('Sí, reabrir')!.click();
    http.expectOne('/api/payroll/periods/4/reopen/').flush(PERIOD);
    fixture.detectChanges();
    expect(el.textContent).toContain('Abierto');
    expect(buttonByText('Recalcular')).toBeDefined();
  });

  it('el detalle del cálculo se despliega y explica el total', () => {
    setup(['RRHH']);
    expect(el.querySelector('.concepts')).toBeNull();

    buttonByText('Ver cálculo')?.click();
    fixture.detectChanges();

    const detalle = el.querySelector('.concepts') as HTMLElement;
    expect(detalle.textContent).toContain('Horas ordinarias');
    expect(detalle.textContent).toContain('7');
  });

  it('el desprendible agrupa las partidas por tipo y cierra con el neto', () => {
    const colombiana = {
      ...PERIOD,
      regime: 'co_formal',
      lines: [
        {
          ...LINE,
          currency: 'COP',
          base_amount: '627000', total: '627000',
          earnings_amount: '675000', deductions_amount: '48000',
          employer_amount: '218760', provisions_amount: '137757',
          employer_cost: '1031517',
          concepts: [
            { ...CONCEPT, id: 1, code: 'salario_basico', name: 'Salario básico', kind: 'earning', amount: '600000' },
            { ...CONCEPT, id: 2, code: 'auxilio_transporte', name: 'Auxilio de transporte', kind: 'earning', amount: '75000' },
            { ...CONCEPT, id: 3, code: 'salud_empleado', name: 'Salud (trabajador)', kind: 'deduction', amount: '24000' },
            { ...CONCEPT, id: 4, code: 'pension_empleado', name: 'Pensión (trabajador)', kind: 'deduction', amount: '24000' },
            { ...CONCEPT, id: 5, code: 'arl', name: 'ARL', kind: 'employer', amount: '41760' },
            { ...CONCEPT, id: 6, code: 'prov_prima', name: 'Provisión de prima', kind: 'provision', amount: '56228' },
          ],
        },
      ],
    };
    setup(['RRHH'], colombiana);
    buttonByText('Ver cálculo')?.click();
    fixture.detectChanges();

    const titulos = Array.from(el.querySelectorAll('.concepts__group th:first-child')).map((t) =>
      t.textContent?.trim(),
    );
    expect(titulos).toEqual(['Devengado', 'Deducciones', 'Aportes de la empresa', 'Provisiones']);

    const pie = el.querySelector('.concepts tfoot')?.textContent ?? '';
    expect(pie).toContain('Neto a pagar');
    // Lo que cuesta la persona no es lo que se le paga, y se dice.
    expect(pie).toContain('Costo para la empresa');
  });

  it('sin deducciones no se habla de costo aparte', () => {
    setup(['RRHH']);
    buttonByText('Ver cálculo')?.click();
    fixture.detectChanges();
    expect(el.querySelector('.concepts tfoot')?.textContent).not.toContain('Costo para la empresa');
  });

  it('los avisos del cálculo se ven junto a la línea', () => {
    setup(['RRHH'], {
      ...PERIOD,
      lines: [{ ...LINE, warnings: ['La tarifa aplicada está por debajo del salario mínimo.'] }],
    });
    expect(el.querySelector('.line-warning')?.textContent).toContain('salario mínimo');
  });

  it('ajusta una línea con motivo y recarga el periodo', () => {
    setup(['RRHH']);
    buttonByText('Ajustar')!.click();
    fixture.detectChanges();
    const amount = el.querySelector('input[type="number"]') as HTMLInputElement;
    const reason = el.querySelector('input[type="text"]') as HTMLInputElement;
    amount.value = '-10'; amount.dispatchEvent(new Event('input'));
    reason.value = 'Anticipo'; reason.dispatchEvent(new Event('input'));
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    const req = http.expectOne('/api/payroll/lines/11/adjust/');
    expect(req.request.body).toEqual({ amount: '-10', reason: 'Anticipo' });
    req.flush({ ...LINE, adjustment: '-10.00', total: '130.00' });
    http.expectOne('/api/payroll/periods/4/').flush({ ...PERIOD, lines: [{ ...LINE, adjustment: '-10.00', total: '130.00', notes: 'Anticipo' }], totals: { USD: '130.00' } });
    fixture.detectChanges();
    expect(el.textContent).toContain('Anticipo');
  });

  it('no envía un ajuste sin motivo', () => {
    setup(['RRHH']);
    buttonByText('Ajustar')!.click();
    fixture.detectChanges();
    const amount = el.querySelector('input[type="number"]') as HTMLInputElement;
    amount.value = '5'; amount.dispatchEvent(new Event('input'));
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    http.expectNone('/api/payroll/lines/11/adjust/');
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('motivo');
  });

  it('muestra el 409 del servidor si el periodo ya estaba cerrado', () => {
    setup(['RRHH']);
    buttonByText('Recalcular')!.click();
    http.expectOne('/api/payroll/periods/4/recalculate/')
      .flush({ detail: 'El periodo está cerrado y no admite cambios.' }, { status: 409, statusText: 'Conflict' });
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('cerrado');
  });
});
