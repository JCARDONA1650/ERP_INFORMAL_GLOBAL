import { DatePipe } from '@angular/common';
import {
  Component,
  ElementRef,
  OnInit,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormArray, FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import {
  DOC_TYPES,
  DocType,
  PURCHASE_KINDS,
  Purchase,
  PurchaseCategory,
  PurchaseKind,
  PurchasesService,
  Supplier,
} from '../../core/purchases/purchases.service';
import { ProjectSummary, ProjectsService } from '../../core/projects/projects.service';
import { CompanyService } from '../../core/tenant/company.service';
import { enumerar } from '../../core/util/texto';
import { I18n } from '../../core/i18n/i18n.service';
import { confirmador } from '../../core/util/confirmar';
import { apiErrorMessage } from '../../core/util/http-error';
import { formatMoney } from '../../core/util/money';
import { PageHeader } from '../../shared/page-header/page-header';

const PAGE_SIZE = 25;

/**
 * Compras: lo que la empresa paga fuera de la nómina.
 *
 * Cada compra deja **un** gasto en Finanzas, enlazado: corregirla lo corrige y
 * borrarla se lo lleva. Por eso aquí no se teclea un importe suelto, sino qué
 * se compró, a quién y con qué papel.
 */
@Component({
  selector: 'app-purchases-page',
  imports: [ReactiveFormsModule, DatePipe, RouterLink, PageHeader],
  template: `
    <app-page-header
      title="Compras"
      subtitle="Materiales, dotación, herramienta y maquinaria. Cada compra deja su gasto en Finanzas, con su proveedor y su soporte."
    >
      <a actions class="btn btn--ghost" [routerLink]="companies.link('compras', 'tablero')">
        Tablero
      </a>
      <button actions class="btn btn--primary" type="button" (click)="nueva()">
        Nueva compra
      </button>
    </app-page-header>

    @if (error(); as mensaje) {
      <p class="alert" role="alert">{{ mensaje }}</p>
    }

    @if (editando()) {
      <form class="panel" [formGroup]="form" (submit)="guardar($event)">
        <h2>{{ form.controls.id.value ? 'Editar compra' : 'Nueva compra' }}</h2>

        <div class="form-row">
          <label>
            Fecha
            <input type="date" formControlName="date" />
          </label>
          <label class="form-row__grow">
            Proveedor
            <select formControlName="supplier">
              <option [value]="0">Elige…</option>
              @for (p of proveedores(); track p.id) {
                <option [value]="p.id">{{ p.name }}</option>
              }
            </select>
          </label>
          <label class="form-row__grow">
            Categoría
            <select formControlName="category">
              <option [value]="0">Elige…</option>
              @for (c of categorias(); track c.id) {
                <option [value]="c.id">{{ c.name }} · {{ c.kind_display }}</option>
              }
            </select>
          </label>
          <label class="form-row__grow">
            Obra
            <select formControlName="project">
              <option [value]="0">Elige…</option>
              @for (o of obras(); track o.id) {
                <option [value]="o.id">{{ o.name }}</option>
              }
            </select>
          </label>
        </div>

        <div class="form-row">
          <label>
            Soporte
            <select formControlName="doc_type">
              @for (d of tiposDocumento; track d.value) {
                <option [value]="d.value">{{ d.label }}</option>
              }
            </select>
          </label>
          <label>
            Número del documento
            <input type="text" formControlName="doc_number" [placeholder]="ejemploDocumento()" />
            <small class="muted">Se puede dejar vacío si es un recibo.</small>
          </label>
          <label>
            Impuesto
            <input type="number" min="0" step="0.01" formControlName="tax" />
          </label>
          <label class="form-row__grow">
            Observaciones
            <input type="text" maxlength="250" formControlName="notes" />
          </label>
        </div>

        <h3>Qué se compró</h3>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Descripción</th><th class="num">Cantidad</th><th>Unidad</th>
                <th class="num">Precio unitario</th><th class="num">Importe</th><th></th>
              </tr>
            </thead>
            <tbody formArrayName="lines">
              @for (linea of lineas.controls; track $index) {
                <tr [formGroupName]="$index">
                  <td><input type="text" formControlName="description" /></td>
                  <td class="num">
                    <input type="number" min="0.001" step="0.001" formControlName="quantity" />
                  </td>
                  <td><input type="text" formControlName="unit" placeholder="galón" /></td>
                  <td class="num">
                    <input type="number" min="0" step="0.01" formControlName="unit_price" />
                  </td>
                  <td class="num">{{ dinero(importeLinea($index)) }}</td>
                  <td>
                    @if (lineas.length > 1) {
                      <button class="btn btn--ghost btn--sm" type="button" (click)="quitarLinea($index)">
                        Quitar
                      </button>
                    }
                  </td>
                </tr>
              }
            </tbody>
            <tfoot>
              <tr>
                <th colspan="4">Subtotal</th>
                <th class="num">{{ dinero(subtotal()) }}</th>
                <th></th>
              </tr>
              <tr>
                <th colspan="4">Total con impuesto</th>
                <th class="num">{{ dinero(total()) }}</th>
                <th></th>
              </tr>
            </tfoot>
          </table>
        </div>

        <div class="actions">
          <button class="btn btn--ghost" type="button" (click)="agregarLinea()">Añadir línea</button>
          <button class="btn btn--primary" type="submit" [disabled]="guardando()">Guardar</button>
          <button class="btn btn--ghost" type="button" (click)="cancelar()">Cancelar</button>
        </div>
      </form>
    }

    <div class="form-row" style="margin-bottom: 1rem">
      <label>
        Obra
        <select [formControl]="filtroObra" (change)="aplicarFiltros()">
          <option [value]="0">Todas</option>
          @for (o of obras(); track o.id) {
            <option [value]="o.id">{{ o.name }}</option>
          }
        </select>
      </label>
      <label>
        Clase
        <select [formControl]="filtroClase" (change)="aplicarFiltros()">
          <option value="">Todas</option>
          @for (k of clases; track k.value) {
            <option [value]="k.value">{{ k.label }}</option>
          }
        </select>
      </label>
      <label>
        Desde
        <input type="date" [formControl]="filtroDesde" (change)="aplicarFiltros()" />
      </label>
      <label>
        Hasta
        <input type="date" [formControl]="filtroHasta" (change)="aplicarFiltros()" />
      </label>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Fecha</th><th>Proveedor</th><th>Categoría</th><th>Obra</th>
            <th>Soporte</th><th class="num">Total</th><th>Adjunto</th><th></th>
          </tr>
        </thead>
        <tbody>
          @for (c of compras(); track c.id) {
            <tr>
              <td>{{ c.date | date: 'dd/MM/yyyy' }}</td>
              <td>{{ c.supplier_name }}</td>
              <td>{{ c.category_name }}</td>
              <td>{{ c.project_name }}</td>
              <td>
                @if (c.doc_number) {
                  {{ c.doc_number }}
                } @else {
                  <span class="badge">Sin número</span>
                }
                @if (c.doc_type === 'informal') {
                  <small class="muted">Recibo</small>
                }
              </td>
              <td class="num">{{ dinero(c.total, c.currency) }}</td>
              <td class="row-actions">
                @if (c.has_attachment) {
                  <button
                    class="btn btn--ghost btn--sm"
                    type="button"
                    [disabled]="abriendo() === c.id"
                    (click)="verAdjunto(c)"
                  >
                    {{ abriendo() === c.id ? 'Abriendo…' : 'Ver' }}
                  </button>
                }
                <button
                  class="btn btn--ghost btn--sm"
                  type="button"
                  [disabled]="subiendo() === c.id"
                  (click)="elegirArchivo(c)"
                >
                  {{ subiendo() === c.id ? 'Subiendo…' : c.has_attachment ? 'Cambiar' : 'Adjuntar' }}
                </button>
              </td>
              <td class="row-actions">
                <button class="btn btn--ghost btn--sm" type="button" (click)="editar(c)">
                  Editar
                </button>
                <button class="btn btn--ghost btn--sm" type="button" (click)="borrar(c)">
                  Quitar
                </button>
              </td>
            </tr>
          } @empty {
            <tr>
              <td colspan="8" class="empty">
                {{ cargando() ? 'Cargando…' : 'No hay compras con esos filtros.' }}
              </td>
            </tr>
          }
        </tbody>
        @if (compras().length) {
          <tfoot>
            <tr>
              <th colspan="5">Total de lo que se ve</th>
              <th class="num">{{ dinero(totalListado()) }}</th>
              <th></th>
              <th></th>
            </tr>
          </tfoot>
        }
      </table>
    </div>

    <input
      #archivo
      type="file"
      class="oculto"
      accept="image/*,application/pdf"
      (change)="subirArchivo($event)"
    />

    @if (totalPaginas() > 1) {
      <nav class="pager" aria-label="Paginación">
        <button class="btn btn--ghost btn--sm" type="button" [disabled]="pagina() <= 1" (click)="irA(pagina() - 1)">
          Anterior
        </button>
        <span>Página {{ pagina() }} de {{ totalPaginas() }}</span>
        <button class="btn btn--ghost btn--sm" type="button" [disabled]="pagina() >= totalPaginas()" (click)="irA(pagina() + 1)">
          Siguiente
        </button>
      </nav>
    }
  `,
  styles: `
    .oculto {
      position: absolute;
      width: 1px;
      height: 1px;
      opacity: 0;
      pointer-events: none;
    }
  `,
})
export class PurchasesPage implements OnInit {
  private readonly fb = inject(FormBuilder);
  /** `confirm`, en el idioma de la pantalla. */
  private readonly preguntar = confirmador();
  private readonly i18n = inject(I18n);
  private readonly api = inject(PurchasesService);
  private readonly projectsApi = inject(ProjectsService);
  protected readonly companies = inject(CompanyService);

  protected readonly clases = PURCHASE_KINDS;
  protected readonly tiposDocumento = DOC_TYPES;

  protected readonly compras = signal<Purchase[]>([]);
  protected readonly proveedores = signal<Supplier[]>([]);
  protected readonly categorias = signal<PurchaseCategory[]>([]);
  protected readonly obras = signal<ProjectSummary[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly cargando = signal(false);
  protected readonly guardando = signal(false);
  protected readonly editando = signal(false);
  /** Id de la compra cuyo adjunto se está subiendo, o null. */
  protected readonly subiendo = signal<number | null>(null);
  /** Id de la compra cuyo soporte se está abriendo, o null. */
  protected readonly abriendo = signal<number | null>(null);
  private readonly archivo = viewChild.required<ElementRef<HTMLInputElement>>('archivo');
  private paraAdjuntar: Purchase | null = null;
  protected readonly pagina = signal(1);
  private readonly cuantas = signal(0);

  protected readonly totalPaginas = computed(() =>
    Math.max(1, Math.ceil(this.cuantas() / PAGE_SIZE)),
  );
  protected readonly totalListado = computed(() =>
    this.compras().reduce((suma, c) => suma + Number(c.total), 0),
  );

  protected readonly filtroObra = this.fb.nonNullable.control<number | 0>(0);
  protected readonly filtroClase = this.fb.nonNullable.control<PurchaseKind | ''>('');
  protected readonly filtroDesde = this.fb.nonNullable.control('');
  protected readonly filtroHasta = this.fb.nonNullable.control('');

  protected readonly form = this.fb.nonNullable.group({
    id: this.fb.nonNullable.control<number | null>(null),
    date: '',
    supplier: 0,
    category: 0,
    project: 0,
    doc_type: this.fb.nonNullable.control<DocType>('formal'),
    doc_number: '',
    tax: '0',
    notes: '',
    lines: this.fb.array([this.lineaVacia()]),
  });

  protected get lineas(): FormArray {
    return this.form.controls.lines;
  }

  constructor() {
    // El aviso de lo que falta estorba en cuanto deja de ser verdad.
    this.form.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => this.error.set(null));
  }

  ngOnInit(): void {
    this.projectsApi.list().subscribe((p) => this.obras.set(p.results));
    this.api.suppliers().subscribe((p) => this.proveedores.set(p.results));
    this.api.categories().subscribe((p) => this.categorias.set(p.results));
    this.cargar();
  }

  // ── listado ──

  private cargar(): void {
    this.cargando.set(true);
    this.api
      .list({
        project: Number(this.filtroObra.value) || null,
        kind: this.filtroClase.value,
        from: this.filtroDesde.value,
        to: this.filtroHasta.value,
        page: this.pagina(),
      })
      .subscribe({
        next: (pagina) => {
          this.compras.set(pagina.results);
          this.cuantas.set(pagina.count);
          this.cargando.set(false);
        },
        error: (err: unknown) => {
          this.cargando.set(false);
          this.error.set(apiErrorMessage(err));
        },
      });
  }

  protected aplicarFiltros(): void {
    this.pagina.set(1);
    this.cargar();
  }

  protected irA(pagina: number): void {
    this.pagina.set(pagina);
    this.cargar();
  }

  // ── formulario ──

  private lineaVacia() {
    return this.fb.nonNullable.group({
      description: '',
      quantity: '1',
      unit: '',
      unit_price: '0',
    });
  }

  protected agregarLinea(): void {
    this.lineas.push(this.lineaVacia());
  }

  protected quitarLinea(indice: number): void {
    this.lineas.removeAt(indice);
  }

  protected importeLinea(indice: number): number {
    const linea = this.lineas.at(indice).getRawValue();
    return Number(linea.quantity || 0) * Number(linea.unit_price || 0);
  }

  protected subtotal(): number {
    return this.lineas.controls.reduce((suma, _, i) => suma + this.importeLinea(i), 0);
  }

  protected total(): number {
    return this.subtotal() + Number(this.form.controls.tax.value || 0);
  }

  protected nueva(): void {
    this.form.reset({
      id: null,
      date: new Date().toISOString().slice(0, 10),
      supplier: 0,
      category: 0,
      project: 0,
      doc_type: 'formal',
      doc_number: '',
      tax: '0',
      notes: '',
    });
    this.lineas.clear();
    this.lineas.push(this.lineaVacia());
    this.error.set(null);
    this.editando.set(true);
  }

  protected editar(c: Purchase): void {
    this.form.reset({
      id: c.id, date: c.date, supplier: c.supplier, category: c.category,
      project: c.project, doc_type: c.doc_type, doc_number: c.doc_number,
      tax: c.tax, notes: c.notes,
    });
    this.lineas.clear();
    for (const linea of c.lines) {
      this.lineas.push(
        this.fb.nonNullable.group({
          description: linea.description,
          // «20.000» viene con los tres decimales de la base; en castellano se
          // lee como veinte mil. Se enseña el número, no la escala.
          quantity: String(Number(linea.quantity)),
          unit: linea.unit,
          unit_price: linea.unit_price,
        }),
      );
    }
    this.error.set(null);
    this.editando.set(true);
  }

  protected cancelar(): void {
    this.editando.set(false);
    this.error.set(null);
  }

  /**
   * El ejemplo del número de documento, según el país.
   *
   * «FE-1234» es la factura electrónica colombiana: en Florida no le dice
   * nada a nadie, y un ejemplo que no se reconoce es peor que ninguno.
   */
  protected readonly ejemploDocumento = computed(() =>
    this.companies.current()?.country === 'CO' ? 'FE-1234' : 'INV-1234',
  );

  protected guardar(evento: Event): void {
    evento.preventDefault();
    const v = this.form.getRawValue();
    const falta = [
      !v.date ? 'la fecha' : '',
      !v.supplier ? 'el proveedor' : '',
      !v.category ? 'la categoría' : '',
      !v.project ? 'la obra' : '',
    ].filter(Boolean);
    if (falta.length) {
      // Las piezas se traducen una a una y el conector también: la frase se
      // arma después. Traducida entera no se encontraría nunca, porque
      // depende de qué falte.
      const partes = falta.map((parte) => this.i18n.t(parte));
      this.error.set(`Falta ${enumerar(partes, this.i18n.t('y'))}.`);
      return;
    }
    const lineas = v.lines.filter((l) => l.description.trim());
    if (!lineas.length) {
      this.error.set('Una compra necesita al menos una línea: qué se compró.');
      return;
    }

    this.guardando.set(true);
    this.error.set(null);
    const cuerpo = {
      date: v.date,
      supplier: Number(v.supplier),
      category: Number(v.category),
      project: Number(v.project),
      doc_type: v.doc_type,
      doc_number: v.doc_number,
      tax: String(v.tax || '0'),
      notes: v.notes,
      lines: lineas,
    };
    const peticion = v.id ? this.api.update(v.id, cuerpo) : this.api.create(cuerpo);
    peticion.subscribe({
      next: () => {
        this.guardando.set(false);
        this.editando.set(false);
        this.cargar();
      },
      error: (err: unknown) => {
        this.guardando.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  protected borrar(c: Purchase): void {
    const seguro = this.preguntar(
      `¿Quitar la compra de ${c.supplier_name}?\n\n` +
        'Su gasto en Finanzas se va con ella: no se queda uno sin el otro.',
    );
    if (!seguro) return;
    this.api.remove(c.id).subscribe({
      next: () => this.cargar(),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  // ── el soporte ──

  /**
   * El papel de la compra: la foto del recibo o el PDF de la factura.
   *
   * Se sube **después** de registrar la compra, que es el orden en que ocurre:
   * primero se teclea lo que se pagó y después se busca el papel. Por eso no
   * es un campo del formulario sino un botón de la fila.
   */
  protected elegirArchivo(c: Purchase): void {
    this.paraAdjuntar = c;
    const input = this.archivo().nativeElement;
    input.value = '';
    input.click();
  }

  protected subirArchivo(evento: Event): void {
    const input = evento.target as HTMLInputElement;
    const archivo = input.files?.[0];
    const compra = this.paraAdjuntar;
    if (!archivo || !compra) return;

    this.subiendo.set(compra.id);
    this.error.set(null);
    this.api.uploadAttachment(compra.id, archivo).subscribe({
      next: () => {
        this.subiendo.set(null);
        this.paraAdjuntar = null;
        this.cargar();
      },
      error: (err: unknown) => {
        this.subiendo.set(null);
        this.paraAdjuntar = null;
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  protected verAdjunto(c: Purchase): void {
    this.abriendo.set(c.id);
    this.error.set(null);
    this.api.attachment(c.id).subscribe({
      next: (archivo) => {
        this.abriendo.set(null);
        const url = URL.createObjectURL(archivo);
        window.open(url, '_blank', 'noopener');
        // Se suelta después: si se revoca en el acto, la pestaña nueva se
        // queda sin nada que mostrar.
        setTimeout(() => URL.revokeObjectURL(url), 60_000);
      },
      error: (err: unknown) => {
        this.abriendo.set(null);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  // ── presentación ──

  protected dinero(valor: number | string, moneda?: string): string {
    return formatMoney(String(valor), moneda ?? this.companies.current()?.currency ?? '');
  }
}
