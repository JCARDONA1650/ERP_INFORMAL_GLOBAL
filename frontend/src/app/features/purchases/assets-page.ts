import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule } from '@angular/forms';

import {
  Asset,
  AssetAlert,
  AssetEvent,
  AssetEventType,
  AssetSchema,
  AssetStatus,
  AssetsService,
} from '../../core/purchases/assets.service';
import { ProjectSummary, ProjectsService } from '../../core/projects/projects.service';
import { Supplier, PurchasesService } from '../../core/purchases/purchases.service';
import { I18n } from '../../core/i18n/i18n.service';
import { CompanyService } from '../../core/tenant/company.service';
import { fechaCorta } from '../../core/util/fecha';
import { confirmador } from '../../core/util/confirmar';
import { apiErrorMessage } from '../../core/util/http-error';
import { formatMoney, formatNumber } from '../../core/util/money';
import { PageHeader } from '../../shared/page-header/page-header';

const PAGE_SIZE = 25;

/**
 * Equipos: la máquina como ficha, no solo como gasto.
 *
 * Aquí entra el Supervisor —es la única pantalla de Compras en la que entra—
 * para ver la máquina de su obra, apuntar el horómetro y avisar de un
 * mantenimiento. Lo que no ve es cuánto costó, y no porque la pantalla lo
 * esconda: el servidor no se lo manda.
 */
@Component({
  selector: 'app-assets-page',
  imports: [ReactiveFormsModule, PageHeader],
  template: `
    <app-page-header
      title="Equipos"
      subtitle="Maquinaria y equipo con lo que pide su país, su historia y lo que está por vencer."
    >
      <span meta>{{ cuantas() }} {{ cuantas() === 1 ? 'equipo' : 'equipos' }}</span>
      @if (esAdmin()) {
        <button actions class="btn btn--primary" type="button" (click)="nuevo()">
          Nuevo equipo
        </button>
      }
    </app-page-header>

    @if (error(); as mensaje) {
      <p class="alert" role="alert">{{ mensaje }}</p>
    }

    @if (aviso(); as mensaje) {
      <p class="notice" role="status">{{ mensaje }}</p>
    }

    @if (avisos().length) {
      <section class="panel panel--warn" aria-label="Vencimientos">
        <h2>Está por vencer</h2>
        <ul class="avisos">
          @for (a of avisos(); track a.asset + a.type) {
            <li>
              <strong>{{ a.asset_name }}</strong>
              <span>{{ a.type_display }}</span>
              <span>{{ fecha(a.due_on) }}</span>
              @if (a.days_left < 0) {
                <span class="badge badge--danger">Vencido hace {{ -a.days_left }} días</span>
              } @else {
                <span class="badge">Faltan {{ a.days_left }} días</span>
              }
            </li>
          }
        </ul>
      </section>
    }

    @if (editando()) {
      <form class="panel" [formGroup]="form" (submit)="guardar($event)">
        <h2>{{ form.controls.id.value ? 'Editar equipo' : 'Nuevo equipo' }}</h2>

        <div class="form-row">
          <label class="form-row__grow">
            Nombre
            <input type="text" formControlName="name" placeholder="Retroexcavadora" />
            <small class="muted">Cómo la llaman en la obra.</small>
          </label>
          <label>
            Marca
            <input type="text" formControlName="brand" />
          </label>
          <label>
            Modelo
            <input type="text" formControlName="model" />
          </label>
          <label>
            Año
            <input type="number" min="1900" max="2100" formControlName="year" />
          </label>
        </div>

        <div class="form-row">
          <label class="form-row__grow">
            Serial, VIN o PIN
            <input type="text" formControlName="serial" />
            <small class="muted">Es lo que prueba de quién es y lo que se denuncia si la roban.</small>
          </label>
          <label class="form-row__grow">
            Serial del motor
            <input type="text" formControlName="engine_serial" />
          </label>
          <label>
            Forma de adquisición
            <select formControlName="acquisition">
              @for (a of esquema()?.acquisitions ?? []; track a.value) {
                <option [value]="a.value">{{ a.label }}</option>
              }
            </select>
          </label>
          <label>
            Estado
            <select formControlName="status">
              @for (e of esquema()?.statuses ?? []; track e.value) {
                <option [value]="e.value">{{ e.label }}</option>
              }
            </select>
          </label>
        </div>

        <div class="form-row">
          <label class="form-row__grow">
            Proveedor o arrendador
            <select formControlName="supplier">
              <option [value]="0">Sin proveedor</option>
              @for (p of proveedores(); track p.id) {
                <option [value]="p.id">{{ p.name }}</option>
              }
            </select>
          </label>
          <label class="form-row__grow">
            Obra actual
            <select formControlName="project">
              <option [value]="0">Sin obra</option>
              @for (o of obras(); track o.id) {
                <option [value]="o.id">{{ o.name }}</option>
              }
            </select>
          </label>
          <label>
            Costo
            <input type="number" min="0" step="0.01" formControlName="cost" />
          </label>
          <label>
            Horómetro
            <input type="number" min="0" step="1" formControlName="hourmeter" />
          </label>
        </div>

        <div class="form-row">
          <label>
            Fecha de compra
            <input type="date" formControlName="bought_on" />
          </label>
          <label>
            Puesta en servicio
            <input type="date" formControlName="in_service_on" />
            <small class="muted">Desde cuándo trabaja.</small>
          </label>
          <label>
            Vida útil (meses)
            <input type="number" min="0" step="1" formControlName="useful_life_months" />
            <small class="muted">La que fije el contador.</small>
          </label>
          <label class="form-row__grow">
            Observaciones
            <input type="text" maxlength="250" formControlName="notes" />
          </label>
        </div>

        @if (esquema()?.schema?.length) {
          <h3>Lo que pide {{ paisLargo() }}</h3>
          <div [formGroup]="datosPais">
            @for (grupo of esquema()!.groups; track grupo) {
              <fieldset class="pais">
                <legend>{{ grupo }}</legend>
                <div class="form-row">
                  @for (campo of camposDe(grupo); track campo.key) {
                    <label [class.form-row__grow]="campo.kind === 'text'">
                      {{ campo.label }}
                      @switch (campo.kind) {
                        @case ('boolean') {
                          <input type="checkbox" [formControlName]="campo.key" />
                        }
                        @case ('date') {
                          <input type="date" [formControlName]="campo.key" />
                        }
                        @case ('number') {
                          <!-- Texto y no «number»: con un campo numérico, lo que
                               el navegador no sabe leer lo tira sin decir nada
                               y el valor que ya estaba guardado se pierde al
                               guardar. Así lo escrito se ve, y el servidor
                               responde si no es un número. -->
                          <input type="text" inputmode="decimal" [formControlName]="campo.key" />
                        }
                        @default {
                          <input type="text" [formControlName]="campo.key" />
                        }
                      }
                      @if (campo.help) {
                        <small class="muted">{{ campo.help }}</small>
                      }
                    </label>
                  }
                </div>
              </fieldset>
            }
          </div>
        }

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
        Estado
        <select [formControl]="filtroEstado" (change)="aplicarFiltros()">
          <option value="">Todos</option>
          @for (e of esquema()?.statuses ?? []; track e.value) {
            <option [value]="e.value">{{ e.label }}</option>
          }
        </select>
      </label>
      <label class="form-row__grow">
        Buscar
        <input type="search" [formControl]="filtroNombre" (change)="aplicarFiltros()" />
      </label>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Equipo</th><th>Serial</th><th>Obra</th><th class="num">Horómetro</th>
            <th>Estado</th><th>Próximo vencimiento</th>
            @if (esAdmin()) {
              <th class="num">Costo</th>
            }
            <th></th>
          </tr>
        </thead>
        <tbody>
          @for (m of equipos(); track m.id) {
            <tr>
              <td>
                <strong>{{ m.name }}</strong>
                @if (m.brand || m.model) {
                  <small class="muted">{{ m.brand }} {{ m.model }}</small>
                }
                @if (!m.is_owned) {
                  <span class="badge">Alquilada</span>
                }
              </td>
              <td>{{ m.serial || '—' }}</td>
              <td>{{ m.project_name || '—' }}</td>
              <td class="num">{{ horas(m.hourmeter) }}</td>
              <td>{{ m.status_display }}</td>
              <td>
                @if (m.next_due; as v) {
                  {{ v.type_display }} · {{ fecha(v.due_on) }}
                  @if (v.days_left < 0) {
                    <span class="badge badge--danger">Vencido</span>
                  }
                } @else {
                  —
                }
              </td>
              @if (esAdmin()) {
                <td class="num">
                  @if (m.is_owned) {
                    {{ dinero(m.cost) }}
                  } @else {
                    <span class="muted">Se paga cada mes</span>
                  }
                </td>
              }
              <td class="row-actions">
                <button class="btn btn--ghost btn--sm" type="button" (click)="verHistoria(m)">
                  Historia
                </button>
                @if (esAdmin()) {
                  <button class="btn btn--ghost btn--sm" type="button" (click)="editar(m)">
                    Editar
                  </button>
                }
              </td>
            </tr>
          } @empty {
            <tr>
              <td [attr.colspan]="esAdmin() ? 8 : 7" class="empty">
                {{ cargando() ? 'Cargando…' : 'No hay equipos con esos filtros.' }}
              </td>
            </tr>
          }
        </tbody>
      </table>
    </div>

    @if (abierto(); as maquina) {
      <section class="panel" aria-label="Historia del equipo">
        <h2>{{ maquina.name }} · historia</h2>

        <form class="form-row" [formGroup]="formEvento" (submit)="anotar($event)">
          <label>
            Qué pasó
            <select formControlName="type">
              @for (t of tiposQuePuedoAnotar(); track t.value) {
                <option [value]="t.value">{{ t.label }}</option>
              }
            </select>
          </label>
          <label>
            Fecha
            <input type="date" formControlName="date" />
          </label>
          <label>
            Vence el
            <input type="date" formControlName="due_on" />
            <small class="muted">Para lo que caduca: una póliza, una declaración.</small>
          </label>
          @if (esAdmin()) {
            <label>
              Costo
              <input type="number" min="0" step="0.01" formControlName="cost" />
              <small class="muted">Si cuesta, deja su gasto en Finanzas.</small>
            </label>
          }
          <label>
            Horómetro
            <input type="number" min="0" step="1" formControlName="hourmeter" />
          </label>
          <label class="form-row__grow">
            Detalle
            <input type="text" maxlength="250" formControlName="notes" />
          </label>
          <button class="btn btn--primary" type="submit" [disabled]="anotando()">Anotar</button>
          <button class="btn btn--ghost" type="button" (click)="cerrarHistoria()">Cerrar</button>
        </form>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Fecha</th><th>Qué pasó</th><th>Vence</th><th class="num">Horómetro</th>
                @if (esAdmin()) {
                  <th class="num">Costo</th>
                }
                <th>Detalle</th>
                @if (esAdmin()) {
                  <th></th>
                }
              </tr>
            </thead>
            <tbody>
              @for (e of eventos(); track e.id) {
                <tr>
                  <td>{{ fecha(e.date) }}</td>
                  <td>{{ e.type_display }}</td>
                  <td>{{ e.due_on ? fecha(e.due_on) : '—' }}</td>
                  <td class="num">{{ e.hourmeter ?? '—' }}</td>
                  @if (esAdmin()) {
                    <td class="num">{{ e.cost ? dinero(e.cost) : '—' }}</td>
                  }
                  <td>{{ e.notes || '—' }}</td>
                  @if (esAdmin()) {
                    <td class="row-actions">
                      <button class="btn btn--ghost btn--sm" type="button" (click)="quitarEvento(e)">
                        Quitar
                      </button>
                    </td>
                  }
                </tr>
              } @empty {
                <tr>
                  <td [attr.colspan]="esAdmin() ? 7 : 5" class="empty">
                    Esta máquina todavía no tiene historia.
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>
    }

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
    .avisos {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.35rem;
    }
    .avisos li {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      align-items: baseline;
    }
    fieldset.pais {
      border: 1px solid var(--border, #d8dde3);
      border-radius: 6px;
      margin: 0 0 0.75rem;
      padding: 0.5rem 0.75rem 0.25rem;
    }
    fieldset.pais legend {
      font-weight: 600;
      padding: 0 0.35rem;
    }
  `,
})
export class AssetsPage implements OnInit {
  private readonly fb = inject(FormBuilder);
  /** `confirm`, en el idioma de la pantalla. */
  private readonly preguntar = confirmador();
  private readonly api = inject(AssetsService);
  private readonly purchasesApi = inject(PurchasesService);
  private readonly projectsApi = inject(ProjectsService);
  private readonly companies = inject(CompanyService);
  private readonly i18n = inject(I18n);

  protected readonly equipos = signal<Asset[]>([]);
  protected readonly obras = signal<ProjectSummary[]>([]);
  protected readonly proveedores = signal<Supplier[]>([]);
  protected readonly esquema = signal<AssetSchema | null>(null);
  protected readonly avisos = signal<AssetAlert[]>([]);
  protected readonly eventos = signal<AssetEvent[]>([]);
  protected readonly abierto = signal<Asset | null>(null);

  protected readonly error = signal<string | null>(null);
  /** Lo que conviene saber aunque no sea un fallo. */
  protected readonly aviso = signal<string | null>(null);
  protected readonly cargando = signal(false);
  protected readonly guardando = signal(false);
  protected readonly anotando = signal(false);
  protected readonly editando = signal(false);
  protected readonly pagina = signal(1);
  protected readonly cuantas = signal(0);

  protected readonly esAdmin = computed(() => this.companies.hasAnyRole(['Administrador']));
  protected readonly totalPaginas = computed(() =>
    Math.max(1, Math.ceil(this.cuantas() / PAGE_SIZE)),
  );
  protected readonly paisLargo = computed(() =>
    this.esquema()?.country === 'US' ? 'Estados Unidos' : 'Colombia',
  );

  /** Un Supervisor apunta lo que vio: el horómetro y el mantenimiento. */
  protected readonly tiposQuePuedoAnotar = computed(() => {
    const esquema = this.esquema();
    if (!esquema) return [];
    if (this.esAdmin()) return esquema.event_types;
    return esquema.event_types.filter((t) =>
      esquema.supervisor_event_types.includes(t.value),
    );
  });

  protected readonly filtroObra = this.fb.nonNullable.control<number | 0>(0);
  protected readonly filtroEstado = this.fb.nonNullable.control<AssetStatus | ''>('');
  protected readonly filtroNombre = this.fb.nonNullable.control('');

  protected readonly form = this.fb.nonNullable.group({
    id: this.fb.nonNullable.control<number | null>(null),
    name: '',
    brand: '',
    model: '',
    year: '',
    serial: '',
    engine_serial: '',
    acquisition: 'cash',
    status: 'active',
    supplier: 0,
    project: 0,
    cost: '0',
    hourmeter: '0',
    bought_on: '',
    in_service_on: '',
    useful_life_months: '',
    notes: '',
  });

  /** Los campos del país se arman cuando llega el esquema: cambian con él. */
  protected datosPais: FormGroup = this.fb.group({});

  protected readonly formEvento = this.fb.nonNullable.group({
    type: this.fb.nonNullable.control<AssetEventType>('maintenance'),
    date: '',
    due_on: '',
    cost: '',
    hourmeter: '',
    notes: '',
  });

  ngOnInit(): void {
    this.api.schema().subscribe((esquema) => {
      this.esquema.set(esquema);
      this.construirCamposDelPais(esquema);
      const primero = this.tiposQuePuedoAnotar()[0];
      if (primero) this.formEvento.controls.type.setValue(primero.value);
    });
    this.projectsApi.list().subscribe((p) => this.obras.set(p.results));
    if (this.esAdmin()) {
      this.purchasesApi.suppliers().subscribe((p) => this.proveedores.set(p.results));
    }
    this.cargarAvisos();
    this.cargar();
  }

  // ── listado ──

  private cargar(): void {
    this.cargando.set(true);
    this.api
      .list({
        project: Number(this.filtroObra.value) || null,
        status: this.filtroEstado.value,
        search: this.filtroNombre.value.trim(),
        page: this.pagina(),
      })
      .subscribe({
        next: (pagina) => {
          this.equipos.set(pagina.results);
          this.cuantas.set(pagina.count);
          this.cargando.set(false);
        },
        error: (err: unknown) => {
          this.cargando.set(false);
          this.error.set(apiErrorMessage(err));
        },
      });
  }

  private cargarAvisos(): void {
    this.api.alerts().subscribe({
      next: (lista) => this.avisos.set(lista),
      error: () => this.avisos.set([]),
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

  // ── los campos del país ──

  private construirCamposDelPais(esquema: AssetSchema): void {
    const grupo: Record<string, unknown> = {};
    for (const campo of esquema.schema) {
      grupo[campo.key] = this.fb.control<string | boolean>(campo.kind === 'boolean' ? false : '');
    }
    this.datosPais = this.fb.group(grupo);
  }

  protected camposDe(grupo: string) {
    return (this.esquema()?.schema ?? []).filter((c) => c.group === grupo);
  }

  /** Lo vacío no se manda: el servidor no guarda lo que no se escribió. */
  private datosPaisLlenos(): Record<string, string | boolean> {
    const crudo = this.datosPais.getRawValue() as Record<string, string | boolean>;
    const salida: Record<string, string | boolean> = {};
    for (const [clave, valor] of Object.entries(crudo)) {
      if (valor === '' || valor === null || valor === false) continue;
      salida[clave] = valor;
    }
    return salida;
  }

  // ── la ficha ──

  protected nuevo(): void {
    this.form.reset({
      id: null, name: '', brand: '', model: '', year: '', serial: '', engine_serial: '',
      acquisition: 'cash', status: 'active', supplier: 0, project: 0, cost: '0',
      hourmeter: '0', bought_on: '', in_service_on: '', useful_life_months: '', notes: '',
    });
    this.datosPais.reset();
    this.error.set(null);
    this.editando.set(true);
  }

  protected editar(m: Asset): void {
    this.form.reset({
      id: m.id,
      name: m.name,
      brand: m.brand,
      model: m.model,
      year: m.year ? String(m.year) : '',
      serial: m.serial,
      engine_serial: m.engine_serial,
      acquisition: m.acquisition,
      status: m.status,
      supplier: m.supplier ?? 0,
      project: m.project ?? 0,
      cost: m.cost ?? '0',
      hourmeter: String(m.hourmeter),
      bought_on: m.bought_on ?? '',
      in_service_on: m.in_service_on ?? '',
      useful_life_months: m.useful_life_months ? String(m.useful_life_months) : '',
      notes: m.notes,
    });
    this.datosPais.reset();
    this.datosPais.patchValue(m.country_data ?? {});
    this.error.set(null);
    this.editando.set(true);
  }

  protected cancelar(): void {
    this.editando.set(false);
    this.error.set(null);
  }

  protected guardar(evento: Event): void {
    evento.preventDefault();
    const v = this.form.getRawValue();
    if (!v.name.trim()) {
      this.error.set('La máquina necesita un nombre: cómo la llaman en la obra.');
      return;
    }

    // Dar de baja desde la ficha es lo mismo que darla de baja desde la
    // historia, y allí sí se pregunta: la máquina deja de contarse y sus
    // vencimientos dejan de avisar. Que dependa de por dónde se entre es lo
    // que no puede ser.
    const abierta = this.abierto();
    if (
      v.status === 'retired' &&
      abierta?.status !== 'retired' &&
      !this.preguntar(
        `¿Dar de baja «${v.name.trim()}»?

` +
          'Deja de contarse entre las máquinas en uso y sus vencimientos dejan de avisar.',
      )
    ) {
      return;
    }

    this.guardando.set(true);
    this.error.set(null);
    const cuerpo = {
      name: v.name,
      brand: v.brand,
      model: v.model,
      year: v.year ? Number(v.year) : null,
      serial: v.serial,
      engine_serial: v.engine_serial,
      acquisition: v.acquisition as Asset['acquisition'],
      status: v.status as AssetStatus,
      supplier: Number(v.supplier) || null,
      project: Number(v.project) || null,
      hourmeter: Number(v.hourmeter) || 0,
      cost: String(v.cost || '0'),
      bought_on: v.bought_on || null,
      in_service_on: v.in_service_on || null,
      useful_life_months: v.useful_life_months ? Number(v.useful_life_months) : null,
      notes: v.notes,
      country_data: this.datosPaisLlenos(),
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

  // ── la historia ──

  protected verHistoria(m: Asset): void {
    this.abierto.set(m);
    this.eventos.set([]);
    this.formEvento.reset({
      type: this.tiposQuePuedoAnotar()[0]?.value ?? 'maintenance',
      date: new Date().toISOString().slice(0, 10),
      due_on: '',
      cost: '',
      hourmeter: '',
      notes: '',
    });
    this.api.events(m.id).subscribe({
      next: (lista) => this.eventos.set(lista),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  protected cerrarHistoria(): void {
    this.abierto.set(null);
    this.aviso.set(null);
  }

  protected quitarEvento(e: AssetEvent): void {
    const maquina = this.abierto();
    if (!maquina) return;
    const conGasto = e.cost
      ? ' Su gasto en Finanzas se va con él: no se queda uno sin el otro.'
      : '';
    if (
      !this.preguntar(
        `¿Quitar «${e.type_display}» del ${this.fecha(e.date)} de «${maquina.name}»?

` +
          `Se borra de la historia de la máquina.${conGasto} Esto no se puede deshacer.`,
      )
    ) {
      return;
    }
    this.api.removeEvent(maquina.id, e.id).subscribe({
      next: () => this.eventos.update((lista) => lista.filter((x) => x.id !== e.id)),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  protected anotar(evento: Event): void {
    evento.preventDefault();
    const maquina = this.abierto();
    if (!maquina) return;
    const v = this.formEvento.getRawValue();
    if (!v.date) {
      this.error.set('Falta la fecha de lo que pasó.');
      return;
    }

    if (v.type === 'retirement') {
      const seguro = this.preguntar(
        `¿Dar de baja «${maquina.name}»?\n\n` +
          'Deja de contarse entre las máquinas en uso y sus vencimientos dejan de avisar.',
      );
      if (!seguro) return;
    }

    // La lectura se guarda igual —es la historia—, pero el horómetro no baja,
    // y si nadie lo dice parece que la pantalla ignoró lo que se escribió.
    const leida = v.hourmeter ? Number(v.hourmeter) : null;
    this.aviso.set(
      leida !== null && leida < maquina.hourmeter
        ? `La lectura es menor que el horómetro actual (${this.horas(maquina.hourmeter)}): queda en la historia, pero el horómetro no baja.`
        : null,
    );

    this.anotando.set(true);
    this.error.set(null);
    this.api
      .addEvent(maquina.id, {
        type: v.type,
        date: v.date,
        due_on: v.due_on || null,
        cost: this.esAdmin() && v.cost ? String(v.cost) : null,
        hourmeter: v.hourmeter ? Number(v.hourmeter) : null,
        notes: v.notes,
      })
      .subscribe({
        next: () => {
          this.anotando.set(false);
          // La ficha de la lista todavía trae el horómetro de antes: sin esto,
          // el siguiente aviso compara contra un número viejo.
          if (leida !== null && leida > maquina.hourmeter) {
            this.abierto.set({ ...maquina, hourmeter: leida });
          }
          this.verHistoria(this.abierto() ?? maquina);
          this.cargarAvisos();
          this.cargar();
        },
        error: (err: unknown) => {
          this.anotando.set(false);
          this.error.set(apiErrorMessage(err));
        },
      });
  }

  // ── presentación ──

  protected fecha(iso: string | null): string {
    return fechaCorta(iso);
  }

  protected dinero(valor: string | undefined): string {
    if (valor === undefined) return '—';
    return formatMoney(valor, this.companies.current()?.currency ?? '');
  }

  /** 4.620 h en Colombia y 4,620 h en Estados Unidos: el separador de miles
   *  es del país del dinero, no del idioma de quien mira. */
  protected horas(valor: number): string {
    return `${formatNumber(valor, this.moneda())} h`;
  }

  private moneda(): string {
    return this.companies.current()?.currency ?? '';
  }
}
