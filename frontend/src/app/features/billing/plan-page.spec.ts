import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { BillingStatus } from '../../core/billing/billing.models';
import { tenantInterceptor } from '../../core/tenant/tenant.interceptor';
import { signInAs } from '../../core/testing/tenant-spec';
import { PlanPage } from './plan-page';

const estado = (extra: Partial<BillingStatus['subscription']> = {}): BillingStatus => ({
  has_plan: true,
  company: 'demo',
  plan: {
    code: 'mini',
    name: 'Mini',
    description: 'Plan de prueba',
    regimes: ['informal'],
    features: {},
  },
  subscription: {
    status: 'active',
    start_date: '2026-12-01',
    end_date: '2027-03-15',
    grace_days: 0,
    days_left: 100,
    in_grace: false,
    is_live: true,
    price_amount: '49.99',
    price_currency: 'USD',
    interval: 'monthly',
    ...extra,
  },
  limits: [
    { limit: 'max_projects', label: 'proyectos', used: 2, allowed: 3 },
    { limit: 'max_employees_total', label: 'trabajadores', used: 10, allowed: 10 },
    { limit: 'max_supervisors', label: 'supervisores', used: 1, allowed: null },
  ],
});

describe('PlanPage', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<PlanPage>;
  let el: HTMLElement;

  const setup = (data: BillingStatus) => {
    TestBed.configureTestingModule({
      imports: [PlanPage],
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([tenantInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    signInAs('Administrador');
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(PlanPage);
    fixture.detectChanges();
    http.expectOne('/api/t/demo/billing/status/').flush(data);
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
  };

  afterEach(() => http.verify());

  const texto = () => el.textContent ?? '';
  const filas = () => Array.from(el.querySelectorAll('tbody tr'));

  it('muestra el plan, el uso y lo que queda disponible', () => {
    setup(estado());
    expect(texto()).toContain('Mini');
    const celdas = filas()[0].querySelectorAll('td');
    expect(celdas[0].textContent?.trim()).toBe('proyectos');
    expect(celdas[1].textContent?.trim()).toBe('2');
    expect(celdas[2].textContent?.trim()).toBe('3');
    expect(celdas[3].textContent?.trim()).toBe('1');
  });

  it('un límite sin tope se muestra como tal', () => {
    setup(estado());
    const celdas = filas()[2].querySelectorAll('td');
    expect(celdas[2].textContent?.trim()).toBe('Sin tope');
    expect(celdas[3].textContent?.trim()).toBe('—');
  });

  it('marca en rojo el límite que ya está lleno', () => {
    setup(estado());
    expect(filas()[1].classList.contains('is-full')).toBe(true);
    expect(filas()[0].classList.contains('is-full')).toBe(false);
  });

  it('con el vencimiento lejos no molesta con avisos', () => {
    setup(estado());
    expect(el.querySelector('.alert')).toBeNull();
  });

  it('avisa cuando el vencimiento está cerca', () => {
    setup(estado({ days_left: 7 }));
    const aviso = el.querySelector('.alert') as HTMLElement;
    expect(aviso.textContent).toContain('vence en 7 días');
  });

  it('avisa el mismo día del vencimiento', () => {
    setup(estado({ days_left: 0 }));
    expect(el.querySelector('.alert')?.textContent).toContain('vence hoy');
  });

  it('dice claramente que está vencido y bloqueado', () => {
    setup(estado({ days_left: -3, is_live: false }));
    const aviso = el.querySelector('.alert') as HTMLElement;
    expect(aviso.textContent).toContain('venció');
    expect(aviso.textContent).toContain('bloqueado');
    expect(texto()).toContain('Vencido');
  });

  it('distingue el periodo de gracia del bloqueo', () => {
    setup(estado({ days_left: -1, is_live: true, in_grace: true, grace_days: 3 }));
    expect(el.querySelector('.alert')?.textContent).toContain('periodo de gracia');
  });

  it('avisa cuando el plan está suspendido', () => {
    setup(estado({ status: 'suspended', is_live: false }));
    expect(el.querySelector('.alert')?.textContent).toContain('suspendido');
    expect(texto()).toContain('Suspendido');
  });

  it('una empresa sin plan lo dice sin alarmar', () => {
    setup({ has_plan: false, company: 'demo' });
    expect(texto()).toContain('no tiene un plan asignado');
    expect(el.querySelector('.alert')).toBeNull();
  });
});
