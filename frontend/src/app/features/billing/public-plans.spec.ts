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
          price: {
            currency: 'COP',
            monthly: '139000.00',
            yearly: '1390000.00',
            yearly_saving: '278000.00',
            yearly_months_free: 2,
          },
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
          price: null,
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

  // `Intl` separa la moneda del número con un espacio duro: sin normalizarlo,
  // buscar 'COP 189.000' no encuentra nada aunque la pantalla lo diga.
  const texto = (nodo: HTMLElement = el) => (nodo.textContent ?? '').replace(/ /g, ' ');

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

  it('enseña la tarifa de lista y cambia a la anual sin recargar', () => {
    setup();
    expect(texto()).toContain('COP 139.000');
    expect(texto()).toContain('al mes');
    // El anual ya se insinúa desde el mensual: es la cifra que compara la gente.
    expect(texto()).toContain('COP 1.390.000');

    const anual = Array.from(el.querySelectorAll('.planes__periodo button')).find((b) =>
      b.textContent?.includes('Pago anual'),
    ) as HTMLButtonElement;
    anual.click();
    fixture.detectChanges();
    expect(texto()).toContain('al año');
    expect(texto()).toContain('COP 115.833'); // 1.390.000 / 12
    expect(texto()).toContain('COP 278.000'); // lo que se ahorra
    http.expectNone('/api/plans/'); // el cambio es de pantalla, no otra consulta
  });

  it('un plan sin tarifa cargada dice «Consultar» y no inventa un número', () => {
    setup();
    const tarjetaUs = Array.from(el.querySelectorAll('.plan')).find((a) =>
      a.textContent?.includes('United States Basic'),
    ) as HTMLElement;
    expect(texto(tarjetaUs)).toContain('Consultar');
    expect(texto(tarjetaUs)).not.toMatch(/USD\s*\d/);
  });

  it('el correo codifica los espacios como %20, no como «+»', () => {
    setup();
    const correo = Array.from(el.querySelectorAll('a')).find((a) =>
      a.getAttribute('href')?.startsWith('mailto:'),
    ) as HTMLAnchorElement;
    const href = correo.getAttribute('href') ?? '';
    // Un `mailto:` no es un formulario web: el cliente de correo deja los «+»
    // tal cual y el asunto llega como «Información+de+planes».
    expect(href).toContain('%20');
    expect(href).not.toContain('+');
  });

  it('cada plan manda su propio mensaje: cuál es y con qué pago', () => {
    setup();
    const tarjeta = Array.from(el.querySelectorAll('.plan')).find((a) =>
      a.textContent?.includes('Colombia Básico'),
    ) as HTMLElement;
    const pedir = tarjeta.querySelector('.plan__pedir') as HTMLAnchorElement;
    const mensual = decodeURIComponent(pedir.getAttribute('href') ?? '');
    expect(mensual).toContain('Colombia Básico');
    expect(mensual).toContain('pago mensual');

    const anual = Array.from(el.querySelectorAll('.planes__periodo button')).find((b) =>
      b.textContent?.includes('Pago anual'),
    ) as HTMLButtonElement;
    anual.click();
    fixture.detectChanges();
    const despues = decodeURIComponent(
      (tarjeta.querySelector('.plan__pedir') as HTMLAnchorElement).getAttribute('href') ?? '',
    );
    expect(despues).toContain('pago anual');
  });

  it('en inglés, los mensajes que se mandan también van en inglés', () => {
    setup();
    // El idioma se recuerda en localStorage, que no se reinicia entre pruebas:
    // sin esto, las que vengan después arrancarían en inglés.
    onTestFinished(() => localStorage.clear());
    const en = Array.from(
      (document.querySelector('app-lang-switch') ?? el).querySelectorAll('button'),
    ).find((b) => b.textContent?.trim() === 'EN') as HTMLButtonElement;
    en.click();
    fixture.detectChanges();

    const correo = Array.from(el.querySelectorAll('a')).find((a) =>
      a.getAttribute('href')?.startsWith('mailto:'),
    ) as HTMLAnchorElement;
    // Quien lee la página en inglés no tiene por qué escribirnos en español.
    expect(decodeURIComponent(correo.getAttribute('href') ?? '')).toContain('Plan information');

    const tarjeta = Array.from(el.querySelectorAll('.plan')).find((a) =>
      a.textContent?.includes('Colombia Básico'),
    ) as HTMLElement;
    const pedir = decodeURIComponent(
      (tarjeta.querySelector('.plan__pedir') as HTMLAnchorElement).getAttribute('href') ?? '',
    );
    expect(pedir).toContain('I am interested');
    expect(pedir).toContain('monthly billing');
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
