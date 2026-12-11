import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { Role } from '../../core/auth/auth.models';
import { AuthService } from '../../core/auth/auth.service';
import { ReportsPage } from './reports-page';
import { signInAs } from '../../core/testing/tenant-spec';

const page = (results: unknown[]) => ({ count: results.length, next: null, previous: null, results });
const ANA = { id: 7, full_name: 'Ana Gomez', document_id: 'CC-1', active: true };
const PERIOD = {
  id: 4, start_date: '2026-11-02', end_date: '2026-11-08', project: null, project_name: null,
  status: 'OPEN', created_at: '', closed_at: null, closed_by: null,
};

describe('ReportsPage', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<ReportsPage>;
  let el: HTMLElement;
  let saved: string[];

  const setup = (roles: Role[], country: 'CO' | 'US' = 'US') => {
    localStorage.clear();
    TestBed.configureTestingModule({
      imports: [ReportsPage],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    signInAs(roles[0] ?? null, undefined, country);
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(ReportsPage);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/projects/').flush(page([{ id: 1, name: 'Montego', slug: 'm', active: true }]));
    if (roles.includes('Administrador') || roles.includes('RRHH')) {
      http.expectOne((r) => r.url === '/api/payroll/periods/').flush(page([PERIOD]));
      // Para la certificación laboral y el balance de prestaciones.
      http.expectOne((r) => r.url === '/api/employees/').flush(page([ANA]));
    }
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
  };

  const section = (id: string) => el.querySelector(`[aria-labelledby="${id}"]`) as HTMLElement;
  const btn = (root: HTMLElement, text: string) =>
    Array.from(root.querySelectorAll('button')).find((b) => b.textContent?.trim() === text) as HTMLButtonElement;
  const setValue = (root: HTMLElement, selector: string, value: string) => {
    const input = root.querySelector(selector) as HTMLInputElement | HTMLSelectElement;
    input.value = value;
    input.dispatchEvent(new Event(input instanceof HTMLSelectElement ? 'change' : 'input'));
  };

  beforeEach(() => {
    saved = [];
    URL.createObjectURL = () => 'blob:r';
    URL.revokeObjectURL = () => undefined;
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      saved.push(this.download);
    });
  });

  afterEach(() => {
    http.verify();
    vi.restoreAllMocks();
  });

  it('el Supervisor solo ve el reporte de asistencia', () => {
    setup(['Supervisor']);
    expect(section('rep-att')).not.toBeNull();
    expect(section('rep-pay')).toBeNull();
    expect(section('rep-fin')).toBeNull();
  });

  it('RRHH ve asistencia y nómina; el Administrador, los tres', () => {
    setup(['RRHH']);
    expect(section('rep-pay')).not.toBeNull();
    expect(section('rep-fin')).toBeNull();
    TestBed.resetTestingModule();
    setup(['Administrador']);
    expect(section('rep-fin')).not.toBeNull();
  });

  it('exige el rango de fechas de asistencia antes de pedir el archivo', () => {
    setup(['Supervisor']);
    btn(section('rep-att'), 'Excel').click();
    fixture.detectChanges();
    http.expectNone((r) => r.url.includes('/reports/'));
    expect(section('rep-att').querySelector('[role="alert"]')?.textContent).toContain('fecha');
  });

  it('descarga asistencia en Excel con el nombre esperado', () => {
    setup(['Supervisor']);
    const root = section('rep-att');
    setValue(root, 'input[formControlName="date_from"]', '2026-11-01');
    setValue(root, 'input[formControlName="date_to"]', '2026-11-30');
    btn(root, 'Excel').click();
    const req = http.expectOne((r) => r.url === '/api/reports/attendance/xlsx/');
    expect(req.request.params.get('date_from')).toBe('2026-11-01');
    req.flush(new Blob(['x']));
    // Empresa de Estados Unidos: el nombre del archivo también va en inglés.
    expect(saved).toEqual(['attendance_2026-11-01_2026-11-30.xlsx']);
  });

  it('descarga la nómina del periodo elegido en PDF', () => {
    setup(['RRHH']);
    const root = section('rep-pay');
    btn(root, 'PDF').click();
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Elige un periodo');

    const select = root.querySelector('select') as HTMLSelectElement;
    select.selectedIndex = 1; // 0 es el marcador «Selecciona…»
    select.dispatchEvent(new Event('change'));
    btn(root, 'PDF').click();
    http.expectOne('/api/reports/payroll/4/pdf/').flush(new Blob(['x']));
    expect(saved).toEqual(['payroll_4.pdf']);
  });

  it('descarga la certificación laboral con el salario solo si se marca', () => {
    setup(['RRHH']);
    const root = section('rep-cer');
    const select = root.querySelector('select') as HTMLSelectElement;
    select.selectedIndex = 1; // 0 es el marcador «Selecciona…»
    select.dispatchEvent(new Event('change'));
    (root.querySelector('input[type="checkbox"]') as HTMLInputElement).click();
    btn(root, 'PDF').click();

    const req = http.expectOne((r) => r.url === '/api/reports/certificate/7/');
    expect(req.request.params.get('salary')).toBe('1');
    req.flush(new Blob(['x']));
    expect(saved).toEqual(['certificate_7.pdf']);
  });

  it('el balance de prestaciones exige el rango', () => {
    setup(['RRHH'], 'CO');
    const root = section('rep-ben');
    btn(root, 'Excel').click();
    fixture.detectChanges();
    http.expectNone((r) => r.url.includes('/reports/benefits/'));
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('fecha');
  });

  it('en Estados Unidos no se ofrece el balance de prestaciones', () => {
    // Prima, cesantías e intereses no existen allí: el reporte salía siempre
    // vacío y su explicación hablaba de «la prima» y «el semestre».
    setup(['RRHH']);
    expect(document.getElementById('rep-ben')).toBeNull();
    // La certificación laboral sí existe en los dos países.
    expect(section('rep-cer')).not.toBeNull();
  });

  it('muestra el mensaje del servidor si el reporte falla', async () => {
    setup(['Supervisor']);
    const root = section('rep-att');
    setValue(root, 'input[formControlName="date_from"]', '2020-01-01');
    setValue(root, 'input[formControlName="date_to"]', '2026-11-30');
    btn(root, 'PDF').click();
    http
      .expectOne((r) => r.url === '/api/reports/attendance/pdf/')
      .flush(new Blob([JSON.stringify({ detail: 'El rango máximo es de 366 días.' })]), { status: 400, statusText: 'Bad Request' });
    await new Promise((r) => setTimeout(r, 20));
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('366 días');
    expect(saved).toEqual([]);
  });
});
