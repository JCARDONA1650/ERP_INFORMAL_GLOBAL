import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { PublicPlans } from './public-plans';

const RESPUESTA = {
  countries: [
    {
      country: 'CO',
      country_name: 'Colombia',
      currency: 'COP',
      plans: [
        {
          code: 'co-basico',
          name: 'Colombia Básico',
          description: 'Para una constructora pequeña que empieza.',
          country: 'CO',
          country_name: 'Colombia',
          currency: 'COP',
          limits: [
            { label: 'Obras a la vez', value: '3' },
            { label: 'Trabajadores', value: '75' },
          ],
          regimes: ['Informal (horas × tarifa)'],
          functions: ['Finanzas por obra'],
        },
      ],
    },
    {
      country: 'US',
      country_name: 'Estados Unidos',
      currency: 'USD',
      plans: [
        {
          code: 'us-basic',
          name: 'United States Basic',
          description: 'Small crew, one jobsite at a time.',
          country: 'US',
          country_name: 'Estados Unidos',
          currency: 'USD',
          limits: [{ label: 'Obras a la vez', value: '3' }],
          regimes: ['Estados Unidos por hora'],
          functions: [],
        },
      ],
    },
  ],
};

describe('PublicPlans', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<PublicPlans>;
  let el: HTMLElement;

  const setup = (respuesta: object = RESPUESTA) => {
    TestBed.configureTestingModule({
      imports: [PublicPlans],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(PublicPlans);
    fixture.detectChanges();
    const req = http.expectOne('/api/plans/');
    req.flush(respuesta);
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
  };

  afterEach(() => http.verify());

  it('pide los planes a la ruta sin empresa: quien mira no tiene una', () => {
    setup();
    // Si la dirección llevara empresa, el interceptor la reescribiría y en la
    // pantalla de ingreso no hay ninguna activa: reventaría antes de pintar.
    expect(el.textContent).toContain('Colombia Básico');
  });

  it('agrupa por país y dice en qué moneda factura cada uno', () => {
    setup();
    expect(el.textContent).toContain('Colombia');
    expect(el.textContent).toContain('Factura en COP');
    expect(el.textContent).toContain('Estados Unidos');
    expect(el.textContent).toContain('Factura en USD');
  });

  it('enseña los topes y lo que liquida cada plan', () => {
    setup();
    expect(el.textContent).toContain('Obras a la vez');
    expect(el.textContent).toContain('Trabajadores');
    expect(el.textContent).toContain('Informal (horas × tarifa)');
  });

  it('no enseña precios: la tarifa se acuerda al contratar', () => {
    setup();
    const texto = el.textContent ?? '';
    expect(texto).not.toMatch(/\$|COP\s*\d|USD\s*\d/);
    expect(texto).toContain('La tarifa se acuerda al contratar');
  });

  it('dice que la empresa y los usuarios los damos de alta nosotros', () => {
    setup();
    expect(el.textContent).toContain('damos de alta');
  });

  it('si la llamada falla lo dice en vez de quedarse en blanco', () => {
    TestBed.configureTestingModule({
      imports: [PublicPlans],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(PublicPlans);
    fixture.detectChanges();
    http.expectOne('/api/plans/').error(new ProgressEvent('error'));
    fixture.detectChanges();
    el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('No se pudieron cargar los planes');
  });
});
