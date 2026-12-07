import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { signInAs } from '../../core/testing/tenant-spec';
import { LetterheadPage } from './letterhead-page';

const MEMBRETE = {
  signature_name: '',
  signature_title: '',
  show_signature_in_payroll: true,
  accent_color: '#2F6FB0',
  header_lines: '',
  footer_text: '',
  has_logo: false,
  has_signature: false,
  company_name: 'Demo',
  header_preview: ['EIN 59-1234567', '100 Biscayne Blvd, Miami'],
  updated_at: '',
};

describe('LetterheadPage', () => {
  let http: HttpTestingController;

  const setup = (datos: object = MEMBRETE) => {
    TestBed.configureTestingModule({
      imports: [LetterheadPage],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    signInAs('Administrador');
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:muestra');
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(LetterheadPage);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/letterhead/' && r.method === 'GET').flush(datos);
    http
      .expectOne((r) => r.url === '/api/letterhead/preview/')
      .flush(new Blob(['%PDF'], { type: 'application/pdf' }));
    fixture.detectChanges();
    return { fixture, el: fixture.nativeElement as HTMLElement };
  };

  const boton = (el: HTMLElement, texto: string) =>
    Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === texto)!;

  afterEach(() => http.verify());

  it('enseña el PDF de verdad, no una imitación', () => {
    const { el } = setup();
    const marco = el.querySelector('iframe');
    expect(marco).not.toBeNull();
    expect(el.textContent).toContain('Los nombres y las cifras');
  });

  it('dice qué sale en la cabecera cuando no se ha escrito nada', () => {
    const { el } = setup();
    expect(el.textContent).toContain('EIN 59-1234567 · 100 Biscayne Blvd, Miami');
  });

  it('advierte de que la firma no es una firma digital', () => {
    const { el } = setup();
    expect(el.textContent).toContain('no es una firma digital');
    expect(el.textContent).toContain('solo en los desprendibles de nómina');
  });

  it('al guardar manda los datos y rehace la muestra', () => {
    const { fixture, el } = setup();
    const pie = el.querySelector('input[formControlName="footer_text"]') as HTMLInputElement;
    pie.value = 'Documento interno';
    pie.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    boton(el, 'Guardar').click();
    const req = http.expectOne({ url: '/api/letterhead/', method: 'PATCH' });
    expect(req.request.body.footer_text).toBe('Documento interno');
    req.flush({ ...MEMBRETE, footer_text: 'Documento interno' });

    http
      .expectOne((r) => r.url === '/api/letterhead/preview/')
      .flush(new Blob(['%PDF'], { type: 'application/pdf' }));
    fixture.detectChanges();
    expect(el.querySelector('[role="status"]')?.textContent).toContain('guardado');
  });

  it('el logo se sube aparte de los datos', () => {
    const { fixture, el } = setup();
    const input = el.querySelector('input[type="file"]') as HTMLInputElement;
    const archivo = new File(['x'], 'logo.png', { type: 'image/png' });
    Object.defineProperty(input, 'files', { value: [archivo] });

    boton(el, 'Subir logo').click();
    input.dispatchEvent(new Event('change'));

    const req = http.expectOne({ url: '/api/letterhead/', method: 'POST' });
    expect(req.request.body.get('field')).toBe('logo');
    expect(req.request.body.get('file')).toBe(archivo);
    req.flush({ ...MEMBRETE, has_logo: true });

    http
      .expectOne((r) => r.url === '/api/letterhead/preview/')
      .flush(new Blob(['%PDF'], { type: 'application/pdf' }));
    fixture.detectChanges();
    expect(boton(el, 'Cambiar logo')).toBeDefined();
    expect(boton(el, 'Quitar logo')).toBeDefined();
  });

  it('sin logo no ofrece quitarlo', () => {
    const { el } = setup();
    expect(boton(el, 'Quitar logo')).toBeUndefined();
  });

  it('un archivo rechazado por el servidor se explica', () => {
    const { fixture, el } = setup();
    const input = el.querySelector('input[type="file"]') as HTMLInputElement;
    Object.defineProperty(input, 'files', {
      value: [new File(['x'], 'logo.png', { type: 'image/png' })],
    });
    boton(el, 'Subir logo').click();
    input.dispatchEvent(new Event('change'));

    http.expectOne({ url: '/api/letterhead/', method: 'POST' }).flush(
      { file: 'Eso no es una imagen que se pueda leer. Sube un PNG o un JPG.' },
      { status: 400, statusText: 'Bad Request' },
    );
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('no es una imagen');
  });

  it('el color llega en minúsculas, que es lo que el selector entiende', () => {
    const { el } = setup({ ...MEMBRETE, accent_color: '#8A1538' });
    const color = el.querySelector('input[type="color"]') as HTMLInputElement;
    expect(color.value).toBe('#8a1538');
  });
});
