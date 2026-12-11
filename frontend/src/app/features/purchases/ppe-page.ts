import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';

import { Employee, EmployeesService } from '../../core/employees/employees.service';
import {
  PpeDelivery,
  PpePending,
  PpeService,
} from '../../core/purchases/ppe.service';
import { ProjectSummary, ProjectsService } from '../../core/projects/projects.service';
import { CompanyService } from '../../core/tenant/company.service';
import { fechaCorta } from '../../core/util/fecha';
import { enumerar } from '../../core/util/texto';
import { I18n } from '../../core/i18n/i18n.service';
import { confirmador } from '../../core/util/confirmar';
import { apiErrorMessage } from '../../core/util/http-error';
import { PageHeader } from '../../shared/page-header/page-header';

const PAGE_SIZE = 25;

/**
 * Dotación: a quién se le entregó qué, y cuándo.
 *
 * Comprar cascos deja un gasto; entregarlos deja una responsabilidad. Aquí no
 * hay importes —una entrega no los tiene—, así que el Supervisor entra y
 * entrega en su obra: es el que está delante de la caja de botas.
 */
@Component({
  selector: 'app-ppe-page',
  imports: [ReactiveFormsModule, PageHeader],
  template: `
    <app-page-header
      title="Dotación"
      subtitle="Quién tiene qué, de qué talla y desde cuándo. Es la prueba de la entrega."
    >
      <span meta>{{ cuantas() }} {{ cuantas() === 1 ? 'entrega' : 'entregas' }}</span>
      <button actions class="btn btn--primary" type="button" (click)="nueva()">
        Nueva entrega
      </button>
    </app-page-header>

    @if (error(); as mensaje) {
      <p class="alert" role="alert">{{ mensaje }}</p>
    }

    @if (pendientes().length) {
      <section class="panel panel--warn" aria-label="A quién le toca">
        <h2>A quién le toca</h2>
        <p class="muted">{{ explicacionDelCiclo() }}</p>
        <ul class="pendientes">
          @for (p of pendientes(); track p.employee) {
            <li>
              <strong>{{ p.employee_name }}</strong>
              @if (p.last_delivery) {
                <span>Última: {{ fecha(p.last_delivery) }}</span>
                <span class="badge">Hace {{ p.days_since }} días</span>
              } @else {
                <span class="badge badge--danger">Nunca ha recibido nada</span>
              }
              <button class="btn btn--ghost btn--sm" type="button" (click)="entregarA(p)">
                Entregar
              </button>
            </li>
          }
        </ul>
      </section>
    }

    @if (editando()) {
      <form class="panel" data-formulario [formGroup]="form" (submit)="guardar($event)">
        <h2>{{ form.controls.id.value ? 'Editar entrega' : 'Nueva entrega' }}</h2>

        <div class="form-row">
          <label class="form-row__grow">
            Trabajador
            <select formControlName="employee">
              <option [value]="0">Elige…</option>
              @for (t of trabajadores(); track t.id) {
                <option [value]="t.id">{{ t.full_name }}</option>
              }
            </select>
          </label>
          <label class="form-row__grow">
            Qué se entregó
            <input type="text" formControlName="item" placeholder="Botas con puntera" />
          </label>
          <label>
            Talla
            <input type="text" maxlength="20" formControlName="size" />
          </label>
          <label>
            Cantidad
            <input type="number" min="0.01" step="0.01" formControlName="quantity" />
          </label>
          <label>
            Fecha de entrega
            <input type="date" formControlName="delivered_on" />
          </label>
        </div>

        <div class="form-row">
          <label class="form-row__grow">
            Obra
            <select formControlName="project">
              <option [value]="0">La del trabajador</option>
              @for (o of obras(); track o.id) {
                <option [value]="o.id">{{ o.name }}</option>
              }
            </select>
          </label>
          <label class="form-row__grow">
            Observaciones
            <input type="text" maxlength="200" formControlName="notes" />
          </label>
          <label class="check">
            <input type="checkbox" formControlName="signed" />
            Firmada por el trabajador
          </label>
        </div>

        <div class="actions">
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
        Trabajador
        <select [formControl]="filtroTrabajador" (change)="aplicarFiltros()">
          <option [value]="0">Todos</option>
          @for (t of trabajadores(); track t.id) {
            <option [value]="t.id">{{ t.full_name }}</option>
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
            <th>Fecha</th><th>Trabajador</th><th>Qué se entregó</th><th>Talla</th>
            <th class="num">Cantidad</th><th>Obra</th><th>Firmada</th><th></th>
          </tr>
        </thead>
        <tbody>
          @for (e of entregas(); track e.id) {
            <tr>
              <td>{{ fecha(e.delivered_on) }}</td>
              <td>{{ e.employee_name }}</td>
              <td>{{ e.item }}</td>
              <td>{{ e.size || '—' }}</td>
              <td class="num">{{ cantidad(e.quantity) }}</td>
              <td>{{ e.project_name || '—' }}</td>
              <td>
                @if (e.signed) {
                  <span class="badge">Sí</span>
                } @else {
                  <span class="muted">No</span>
                }
              </td>
              <td class="row-actions">
                <button class="btn btn--ghost btn--sm" type="button" (click)="editar(e)">
                  Editar
                </button>
                <button class="btn btn--ghost btn--sm" type="button" (click)="borrar(e)">
                  Quitar
                </button>
              </td>
            </tr>
          } @empty {
            <tr>
              <td colspan="8" class="empty">
                {{ cargando() ? 'Cargando…' : 'No hay entregas con esos filtros.' }}
              </td>
            </tr>
          }
        </tbody>
      </table>
    </div>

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
    .panel--warn {
      border-left: 4px solid var(--warn, #c77700);
    }
    .pendientes {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.35rem;
    }
    .pendientes li {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      align-items: baseline;
    }
    label.check {
      flex-direction: row;
      align-items: center;
      gap: 0.4rem;
    }
  `,
})
export class PpePage implements OnInit {
  private readonly fb = inject(FormBuilder);
  /** `confirm`, en el idioma de la pantalla. */
  private readonly preguntar = confirmador();
  private readonly i18n = inject(I18n);
  private readonly api = inject(PpeService);
  private readonly employeesApi = inject(EmployeesService);
  private readonly projectsApi = inject(ProjectsService);
  private readonly companies = inject(CompanyService);

  protected readonly entregas = signal<PpeDelivery[]>([]);
  protected readonly trabajadores = signal<Employee[]>([]);
  protected readonly obras = signal<ProjectSummary[]>([]);
  protected readonly pendientes = signal<PpePending[]>([]);
  protected readonly diasDelCiclo = signal(120);

  protected readonly error = signal<string | null>(null);
  protected readonly cargando = signal(false);
  protected readonly guardando = signal(false);
  protected readonly editando = signal(false);
  protected readonly pagina = signal(1);
  protected readonly cuantas = signal(0);

  protected readonly totalPaginas = computed(() =>
    Math.max(1, Math.ceil(this.cuantas() / PAGE_SIZE)),
  );

  /** La obligación es colombiana; los días que se cuentan, de cualquier país. */
  protected readonly explicacionDelCiclo = computed(() =>
    this.companies.current()?.country === 'CO'
      ? 'En Colombia la dotación va tres veces al año para quien gana hasta dos salarios mínimos (artículo 230 del CST). Aquí solo se cuentan los días desde la última entrega: a quién le corresponde lo sabes tú.'
      : 'Son los trabajadores sin entrega registrada en los últimos cuatro meses.',
  );

  protected readonly filtroObra = this.fb.nonNullable.control<number | 0>(0);
  protected readonly filtroTrabajador = this.fb.nonNullable.control<number | 0>(0);
  protected readonly filtroDesde = this.fb.nonNullable.control('');
  protected readonly filtroHasta = this.fb.nonNullable.control('');

  protected readonly form = this.fb.nonNullable.group({
    id: this.fb.nonNullable.control<number | null>(null),
    employee: 0,
    item: '',
    size: '',
    quantity: '1',
    delivered_on: '',
    project: 0,
    signed: false,
    notes: '',
  });

  constructor() {
    // El aviso de lo que falta estorba en cuanto deja de ser verdad.
    this.form.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => this.error.set(null));
  }

  ngOnInit(): void {
    this.employeesApi
      .list({ active: 'true', pageSize: 200 })
      .subscribe((p) => this.trabajadores.set(p.results));
    this.projectsApi.list().subscribe((p) => this.obras.set(p.results));
    this.cargarPendientes();
    this.cargar();
  }

  // ── listado ──

  private cargar(): void {
    this.cargando.set(true);
    this.api
      .list({
        project: Number(this.filtroObra.value) || null,
        employee: Number(this.filtroTrabajador.value) || null,
        from: this.filtroDesde.value,
        to: this.filtroHasta.value,
        page: this.pagina(),
      })
      .subscribe({
        next: (pagina) => {
          this.entregas.set(pagina.results);
          this.cuantas.set(pagina.count);
          this.cargando.set(false);
        },
        error: (err: unknown) => {
          this.cargando.set(false);
          this.error.set(apiErrorMessage(err));
        },
      });
  }

  private cargarPendientes(): void {
    this.api.pending().subscribe({
      next: (r) => {
        this.pendientes.set(r.workers);
        this.diasDelCiclo.set(r.days);
      },
      error: () => this.pendientes.set([]),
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

  protected nueva(trabajador = 0): void {
    this.form.reset({
      id: null,
      employee: trabajador,
      item: '',
      size: '',
      quantity: '1',
      delivered_on: new Date().toISOString().slice(0, 10),
      project: 0,
      signed: false,
      notes: '',
    });
    this.error.set(null);
    this.editando.set(true);
    this.alaVista();
  }

  protected entregarA(p: PpePending): void {
    this.nueva(p.employee);
  }

  protected editar(e: PpeDelivery): void {
    this.form.reset({
      id: e.id, employee: e.employee, item: e.item, size: e.size,
      quantity: e.quantity, delivered_on: e.delivered_on, project: e.project ?? 0,
      signed: e.signed, notes: e.notes,
    });
    this.error.set(null);
    this.editando.set(true);
    this.alaVista();
  }

  /** El formulario sale debajo de «A quién le toca»: con ocho nombres encima,
   *  sin esto parece que el botón no hizo nada. */
  private alaVista(): void {
    setTimeout(() =>
      document.querySelector('[data-formulario]')?.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
      }),
    );
  }

  protected cancelar(): void {
    this.editando.set(false);
    this.error.set(null);
  }

  protected guardar(evento: Event): void {
    evento.preventDefault();
    const v = this.form.getRawValue();
    const falta = [
      !v.employee ? 'el trabajador' : '',
      !v.item.trim() ? 'qué se entregó' : '',
      !v.delivered_on ? 'la fecha de entrega' : '',
    ].filter(Boolean);
    if (falta.length) {
      // Las piezas se traducen una a una y el conector también: la frase se
      // arma después. Traducida entera no se encontraría nunca, porque
      // depende de qué falte.
      const partes = falta.map((parte) => this.i18n.t(parte));
      this.error.set(`Falta ${enumerar(partes, this.i18n.t('y'))}.`);
      return;
    }

    this.guardando.set(true);
    this.error.set(null);
    const cuerpo = {
      employee: Number(v.employee),
      item: v.item,
      size: v.size,
      quantity: String(v.quantity || '1'),
      delivered_on: v.delivered_on,
      project: Number(v.project) || null,
      signed: v.signed,
      notes: v.notes,
    };
    const peticion = v.id ? this.api.update(v.id, cuerpo) : this.api.create(cuerpo);
    peticion.subscribe({
      next: () => {
        this.guardando.set(false);
        this.editando.set(false);
        this.cargarPendientes();
        this.cargar();
      },
      error: (err: unknown) => {
        this.guardando.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  protected borrar(e: PpeDelivery): void {
    const seguro = this.preguntar(
      `¿Quitar la entrega de «${e.item}» a ${e.employee_name}?\n\n` +
        'Quitarla borra la prueba de que se entregó.',
    );
    if (!seguro) return;
    this.api.remove(e.id).subscribe({
      next: () => {
        this.cargarPendientes();
        this.cargar();
      },
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  // ── presentación ──

  protected fecha(iso: string | null): string {
    return fechaCorta(iso);
  }

  /** «1» y no «1.00»: son pares de botas, no dinero. */
  protected cantidad(valor: string): string {
    return String(Number(valor));
  }
}
