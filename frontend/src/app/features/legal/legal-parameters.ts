import { Component, OnInit, computed, inject, signal } from '@angular/core';

import { LegalField, LegalParameters, readPath } from '../../core/legal/legal.models';
import { LegalService } from '../../core/legal/legal.service';
import { apiErrorMessage } from '../../core/util/http-error';
import { PageHeader } from '../../shared/page-header/page-header';

/** Unidad que se muestra junto al campo, para que no haya dudas al teclear. */
const SUFIJO: Record<string, string> = {
  percent: '%',
  hours: 'h',
  multiplier: '×',
};

const PRIMERO_DE_ENERO = (anio: number) => `${anio}-01-01`;

@Component({
  selector: 'app-legal-parameters',
  imports: [PageHeader],
  template: `
    <app-page-header
      title="Parámetros legales"
      subtitle="Los valores con los que se liquida la nómina. Lo que no cambies aquí se hereda de los valores oficiales del país."
    />

    <div class="filters">
      <label>
        Vigentes el
        <input type="date" [value]="fecha()" (change)="cambiarFecha(texto($event))" />
      </label>
      <span class="muted">
        Cambia la fecha para ver los valores que regían ese día.
      </span>
    </div>

    @if (error(); as mensaje) {
      <p class="alert" role="alert">{{ mensaje }}</p>
    }

    @if (datos(); as d) {
      <p class="muted sources">
        @if (d.official_set) {
          Oficiales: <strong>{{ d.official_set.name }}</strong> (desde {{ d.official_set.effective_from }}).
        } @else {
          <strong>No hay valores oficiales cargados</strong> para esta fecha.
        }
        @if (d.company_set) {
          · Propios de la empresa desde {{ d.company_set.effective_from }}.
        }
      </p>

      @if (d.missing.length) {
        <p class="alert alert--warn">
          Faltan {{ d.missing.length }} valor(es) obligatorio(s) para liquidar con todas las
          reglas del país. Están marcados abajo.
        </p>
      }

      <form (submit)="guardar($event)">
        @for (grupo of d.groups; track grupo) {
          <section class="grupo">
            <h2>{{ grupo }}</h2>
            <div class="campos">
              @for (campo of camposDe(grupo); track campo.path) {
                <div class="campo" [class.campo--falta]="falta(campo)">
                  <label [attr.for]="campo.path">
                    {{ campo.label }}
                    @if (sufijo(campo)) {
                      <span class="unidad">{{ sufijo(campo) }}</span>
                    }
                  </label>

                  @if (campo.kind === 'boolean') {
                    <input
                      type="checkbox"
                      [id]="campo.path"
                      [checked]="valorBooleano(campo)"
                      (change)="editar(campo, marcado($event))"
                    />
                  } @else {
                    <input
                      [id]="campo.path"
                      [type]="campo.kind === 'time' ? 'time' : 'text'"
                      inputmode="decimal"
                      [value]="valor(campo)"
                      (input)="editar(campo, texto($event))"
                    />
                  }

                  <div class="pie">
                    @if (errorDe(campo); as e) {
                      <small class="error">{{ e }}</small>
                    } @else if (campo.help) {
                      <small class="muted">{{ campo.help }}</small>
                    }
                    <span class="origen">
                      @if (esPropio(campo)) {
                        <span class="badge">Valor de la empresa</span>
                        <button class="link" type="button" (click)="devolver(campo)">
                          volver al oficial
                        </button>
                      } @else if (valor(campo)) {
                        <span class="muted">heredado</span>
                      } @else if (campo.required) {
                        <span class="pendiente">falta</span>
                      }
                    </span>
                  </div>
                </div>
              }
            </div>
          </section>
        }

        <div class="acciones">
          <label class="acciones__desde">
            Vigente desde
            <input type="date" [value]="vigenteDesde()" (change)="cambiarVigencia(texto($event))" />
          </label>
          <button class="btn btn--primary" type="submit" [disabled]="!hayCambios() || guardando()">
            Guardar {{ cuantosCambios() }}
          </button>
          @if (hayCambios()) {
            <button class="btn btn--ghost" type="button" (click)="descartar()">Descartar</button>
          }
          @if (guardado(); as mensaje) {
            <span class="acciones__hecho" role="status">{{ mensaje }}</span>
          } @else {
            <span class="muted">
              Lo que guardes rige desde esa fecha en adelante. La mayoría de las cifras
              cambian el 1 de enero, pero no todas: en Colombia la jornada y los recargos
              cambian a mitad de año.
            </span>
          }
        </div>
      </form>
    } @else if (!error()) {
      <p class="muted">Cargando…</p>
    }
  `,
  styles: `
    .filters {
      display: flex;
      align-items: center;
      gap: 16px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }
    .sources {
      margin: 0 0 12px;
    }
    .grupo {
      margin-bottom: 24px;
    }
    .grupo h2 {
      margin: 0 0 10px;
      font-size: 15px;
      color: var(--accent);
    }
    .campos {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
      gap: 14px;
    }
    .campo {
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding: 12px;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      background: var(--surface);
    }
    .campo--falta {
      border-color: rgba(201, 168, 76, 0.55);
    }
    .campo label {
      font-size: 13px;
      font-weight: 600;
    }
    .unidad {
      margin-left: 4px;
      color: var(--muted);
      font-weight: 400;
    }
    .pie {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      min-height: 18px;
    }
    .pie small {
      font-size: 11px;
      line-height: 1.3;
      flex: 1 1 140px;
    }
    .origen {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
    }
    .error {
      color: var(--danger);
    }
    .pendiente {
      color: var(--accent);
      font-weight: 600;
    }
    .link {
      padding: 0;
      border: none;
      background: none;
      color: var(--accent);
      font: inherit;
      font-size: 11px;
      text-decoration: underline;
      cursor: pointer;
    }
    .acciones__desde {
      display: flex;
      flex-direction: column;
      gap: 4px;
      font-size: 13px;
    }
    .acciones__hecho {
      color: var(--accent);
      font-size: 13px;
    }
    .acciones {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      position: sticky;
      bottom: 0;
      padding: 12px 0;
      background: var(--bg);
    }
    .alert--ok,
    .alert--warn {
      border-color: rgba(201, 168, 76, 0.5);
      color: var(--accent);
      background: rgba(201, 168, 76, 0.1);
    }
  `,
})
export class LegalParametersPage implements OnInit {
  private readonly api = inject(LegalService);

  protected readonly datos = signal<LegalParameters | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly guardado = signal<string | null>(null);
  protected readonly guardando = signal(false);
  /** Fecha en la que se miran los valores: «¿qué regía este día?». */
  protected readonly fecha = signal(new Date().toISOString().slice(0, 10));
  /** Fecha desde la que regirá lo que se guarde. Por defecto, el 1 de enero. */
  protected readonly vigenteDesde = signal(PRIMERO_DE_ENERO(new Date().getFullYear()));

  /** Lo que el usuario ha tecleado y aún no se ha guardado. */
  private readonly cambios = signal<Record<string, string>>({});
  /** Errores que devolvió el servidor, por ruta. */
  private readonly errores = signal<Record<string, string>>({});

  protected readonly hayCambios = computed(() => Object.keys(this.cambios()).length > 0);
  protected readonly anio = computed(() => Number(this.fecha().slice(0, 4)));

  ngOnInit(): void {
    this.cargar();
  }

  protected cambiarVigencia(nueva: string): void {
    if (nueva) this.vigenteDesde.set(nueva);
  }

  protected cambiarFecha(nueva: string): void {
    if (!nueva) return;
    this.fecha.set(nueva);
    this.cambios.set({});
    this.errores.set({});
    this.cargar();
  }

  private cargar(): void {
    this.error.set(null);
    this.api.load(this.fecha()).subscribe({
      next: (d) => {
        this.datos.set(d);
        // Guardar, por defecto, sobre el tramo que de verdad rige ese día. Si
        // no, editando en diciembre se escribía en el juego de enero y el de
        // julio lo tapaba: el valor no cambiaba y no se entendía por qué.
        this.vigenteDesde.set(
          d.company_set?.effective_from ?? PRIMERO_DE_ENERO(this.anio()),
        );
      },
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  /** Valor tecleado en un `<input>` de texto o fecha. */
  protected texto(evento: Event): string {
    return (evento.target as HTMLInputElement).value;
  }

  /** Estado de una casilla de verificación. */
  protected marcado(evento: Event): boolean {
    return (evento.target as HTMLInputElement).checked;
  }

  // ── lectura ──

  protected camposDe(grupo: string): LegalField[] {
    return (this.datos()?.schema ?? []).filter((c) => c.group === grupo);
  }

  protected valor(campo: LegalField): string {
    const pendiente = this.cambios()[campo.path];
    if (pendiente !== undefined) return pendiente;
    const guardado = readPath(this.datos()?.values, campo.path);
    return guardado === null ? '' : String(guardado);
  }

  protected valorBooleano(campo: LegalField): boolean {
    const texto = this.valor(campo);
    return texto === 'true' || texto === 'True';
  }

  protected sufijo(campo: LegalField): string {
    return SUFIJO[campo.kind] ?? '';
  }

  /** ¿Lo puso la empresa, o se está heredando del país? */
  protected esPropio(campo: LegalField): boolean {
    return readPath(this.datos()?.company_values, campo.path) !== null;
  }

  protected falta(campo: LegalField): boolean {
    return (this.datos()?.missing ?? []).includes(campo.path) && !this.cambios()[campo.path];
  }

  protected errorDe(campo: LegalField): string | null {
    return this.errores()[campo.path] ?? null;
  }

  protected cuantosCambios(): string {
    const total = Object.keys(this.cambios()).length;
    if (total === 0) return '';
    return total === 1 ? '1 cambio' : `${total} cambios`;
  }

  // ── edición ──

  protected editar(campo: LegalField, valor: string | boolean): void {
    this.guardado.set(null);
    const texto = typeof valor === 'boolean' ? String(valor) : valor;
    this.cambios.update((actual) => ({ ...actual, [campo.path]: texto }));
    if (this.errores()[campo.path]) {
      this.errores.update(({ [campo.path]: _quitado, ...resto }) => resto);
    }
  }

  protected descartar(): void {
    this.cambios.set({});
    this.errores.set({});
  }

  protected guardar(evento?: Event): void {
    evento?.preventDefault();
    if (!this.hayCambios() || this.guardando()) return;
    this.guardando.set(true);
    this.error.set(null);
    this.errores.set({});

    this.api.save(this.vigenteDesde(), this.cambios()).subscribe({
      next: (resultado) => {
        this.guardando.set(false);
        this.cambios.set({});
        this.guardado.set(
          `Guardado: ${resultado.saved.length} valor(es), vigentes desde ${resultado.set.effective_from}.`,
        );
        this.cargar();
      },
      error: (err: unknown) => {
        this.guardando.set(false);
        const cuerpo = (err as { error?: { code?: string; errors?: Record<string, string> } }).error;
        if (cuerpo?.code === 'invalid_values' && cuerpo.errors) {
          this.errores.set(cuerpo.errors);
          this.error.set('Revisa los valores marcados: no se guardó ninguno.');
        } else {
          this.error.set(apiErrorMessage(err));
        }
      },
    });
  }

  protected devolver(campo: LegalField): void {
    this.guardado.set(null);
    this.api.revert(this.fecha(), campo.path).subscribe({
      next: () => {
        this.guardado.set(`«${campo.label}» vuelve al valor oficial del país.`);
        this.cargar();
      },
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }
}
