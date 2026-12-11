import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { signInAs } from '../../core/testing/tenant-spec';
import { PurchasesPage } from './purchases-page';

const page = (results: unknown[]) => ({ count: results.length, next: null, previous: null, results });

const OBRA = { id: 1, name: 'Torre Chapinero', slug: 'torre', active: true };
const PROVEEDOR = {
  id: 7, tax_id: '900123456', name: 'El Tornillo', contact_name: '', phone: '',
  email: '', city: '', notes: '', active: true, purchases: 2,
};
const CATEGORIA = { id: 3, name: 'Pintura', kind: 'material', kind_display: 'Material de obra', active: true };
const COMPRA = {
  id: 11, date: '2026-12-02', supplier: 7, supplier_name: 'El Tornillo',
  category: 3, category_name: 'Pintura', category_kind: 'material',
  project: 1, project_name: 'Torre Chapinero', doc_type: 'formal', doc_number: 'FE-2041',
  subtotal: '1840000.00', tax: '349600.00', total: '2189600.00', currency: 'COP',
  notes: '', lines: [], expense_id: 99, has_attachment: false, created_at: '',
};

describe('PurchasesPage', () => {
  let http: HttpTestingController;

  const setup = (compras: unknown[] = [COMPRA]) => {
    TestBed.configureTestingModule({
      imports: [PurchasesPage],
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    signInAs('Administrador');
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(PurchasesPage);
    fixture.detectChanges();
    http.expectOne((r) => r.url === '/api/projects/').flush(page([OBRA]));
    http.expectOne((r) => r.url === '/api/suppliers/').flush(page([PROVEEDOR]));
    http.expectOne((r) => r.url === '/api/purchase-categories/').flush(page([CATEGORIA]));
    http.expectOne((r) => r.url === '/api/purchases/').flush(page(compras));
    fixture.detectChanges();
    return { fixture, el: fixture.nativeElement as HTMLElement };
  };

  const boton = (el: HTMLElement, texto: string) =>
    Array.from(el.querySelectorAll('button')).find((b) => b.textContent?.trim() === texto)!;

  afterEach(() => http.verify());

  it('lista las compras con su proveedor y su total', () => {
    const { el } = setup();
    expect(el.textContent).toContain('El Tornillo');
    expect(el.textContent).toContain('FE-2041');
    // En pesos, sin decimales.
    expect(el.textContent).toContain('2.189.600');
  });

  it('una compra sin número se marca como tal', () => {
    const { el } = setup([{ ...COMPRA, doc_number: '', doc_type: 'informal' }]);
    expect(el.textContent).toContain('Sin número');
    expect(el.textContent).toContain('Recibo');
  });

  it('filtrar por obra vuelve a la primera página', () => {
    const { fixture, el } = setup();
    const select = el.querySelector('select') as HTMLSelectElement;
    select.value = '1';
    select.dispatchEvent(new Event('change'));

    const req = http.expectOne((r) => r.url === '/api/purchases/');
    expect(req.request.params.get('project')).toBe('1');
    expect(req.request.params.has('page')).toBe(false);
    req.flush(page([COMPRA]));
    fixture.detectChanges();
  });

  it('exige la fecha, el proveedor, la categoría y la obra', () => {
    const { fixture, el } = setup();
    boton(el, 'Nueva compra').click();
    fixture.detectChanges();
    (el.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();

    http.expectNone((r) => r.method === 'POST');
    // Empresa de Estados Unidos: las piezas de «qué falta» vienen en inglés.
    const aviso = el.querySelector('[role="alert"]')?.textContent ?? '';
    expect(aviso).toContain('the supplier');
    expect(aviso).toContain('the jobsite');
  });

  it('el total de la compra sale de las líneas más el impuesto', () => {
    const { fixture, el } = setup();
    boton(el, 'Nueva compra').click();
    fixture.detectChanges();

    const escribir = (selector: string, valor: string) => {
      const campo = el.querySelector(selector) as HTMLInputElement | HTMLSelectElement;
      campo.value = valor;
      campo.dispatchEvent(new Event(campo instanceof HTMLSelectElement ? 'change' : 'input'));
    };
    escribir('input[formControlName="quantity"]', '10');
    escribir('input[formControlName="unit_price"]', '85000');
    escribir('input[formControlName="tax"]', '161500');
    fixture.detectChanges();

    // La empresa de la prueba es de Estados Unidos: dólares con decimales.
    const pie = el.querySelector('tfoot')?.textContent ?? '';
    expect(pie).toContain('850,000.00');
    expect(pie).toContain('1,011,500.00');
  });

  it('el soporte se adjunta desde la fila, no desde el formulario', () => {
    const { fixture, el } = setup();
    // Se sube **después** de registrar la compra: primero se teclea lo que se
    // pagó y luego se busca el papel.
    expect(boton(el, 'Adjuntar')).toBeDefined();

    const input = el.querySelector('input[type="file"]') as HTMLInputElement;
    const archivo = new File(['%PDF'], 'factura.pdf', { type: 'application/pdf' });
    Object.defineProperty(input, 'files', { value: [archivo] });
    boton(el, 'Adjuntar').click();
    input.dispatchEvent(new Event('change'));

    const req = http.expectOne({ url: '/api/purchases/11/attachment/', method: 'POST' });
    expect(req.request.body.get('attachment')).toBe(archivo);
    req.flush({ ...COMPRA, has_attachment: true });
    http.expectOne((r) => r.url === '/api/purchases/').flush(page([{ ...COMPRA, has_attachment: true }]));
    fixture.detectChanges();

    expect(boton(el, 'Cambiar')).toBeDefined();
  });

  it('el soporte se abre pidiéndolo, no con un enlace', () => {
    // Un `<a href>` no pasa por el interceptor —le falta el prefijo de la
    // empresa— ni lleva el token: daba 404 y después 401.
    const { el } = setup([{ ...COMPRA, has_attachment: true }]);
    const crear = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:x');
    const abrir = vi.spyOn(window, 'open').mockReturnValue(null);
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);

    boton(el, 'Ver').click();
    const req = http.expectOne({ url: '/api/purchases/11/attachment/', method: 'GET' });
    expect(req.request.responseType).toBe('blob');
    req.flush(new Blob(['%PDF'], { type: 'application/pdf' }));

    expect(crear).toHaveBeenCalled();
    expect(abrir).toHaveBeenCalledWith('blob:x', '_blank', 'noopener');
  });

  it('la cantidad de una línea no se lee como veinte mil', () => {
    const { fixture, el } = setup([
      { ...COMPRA, lines: [{ id: 1, description: 'Pintura', quantity: '20.000', unit: 'galón', unit_price: '92000.00', amount: '1840000.00' }] },
    ]);
    boton(el, 'Editar').click();
    fixture.detectChanges();

    const cantidad = el.querySelector('input[formControlName="quantity"]') as HTMLInputElement;
    expect(cantidad.value).toBe('20');
  });

  it('al quitar una compra avisa de que su gasto se va con ella', () => {
    const { fixture, el } = setup();
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true);
    boton(el, 'Quitar').click();

    // Empresa de Estados Unidos: la pregunta va en inglés, como la pantalla.
    expect(confirmar.mock.calls[0][0]).toContain('Finance');
    http.expectOne({ url: '/api/purchases/11/', method: 'DELETE' }).flush(null);
    http.expectOne((r) => r.url === '/api/purchases/').flush(page([]));
    fixture.detectChanges();
  });
});
