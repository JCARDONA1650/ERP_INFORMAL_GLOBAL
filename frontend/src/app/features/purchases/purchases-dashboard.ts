import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { I18n } from '../../core/i18n/i18n.service';
import { PpeService, PurchasesOverview } from '../../core/purchases/ppe.service';
import { PurchaseKind } from '../../core/purchases/purchases.service';
import { CompanyService } from '../../core/tenant/company.service';
import { fechaCorta } from '../../core/util/fecha';
import { apiErrorMessage } from '../../core/util/http-error';
import { formatMoney } from '../../core/util/money';
import { PageHeader } from '../../shared/page-header/page-header';

// Lienzo fijo de la gráfica de meses; el SVG se escala al ancho.
const W = 820;
const TOP = 16;
const BOTTOM = 220;
const LEFT = 70;
const RIGHT = 16;

/** Un color por clase de compra. Se repiten en la leyenda y en las barras. */
const COLOR: Record<PurchaseKind, string> = {
  material: '#2f6fb0',
  ppe: '#4b9e6a',
  tool: '#c99a2e',
  equipment: '#9a5ba8',
};

interface Tramo {
  kind: PurchaseKind;
  label: string;
  y: number;
  height: number;
  value: number;
}

/**
 * El tablero de compras: cinco preguntas con respuesta.
 *
 * La que decide es la segunda —lo gastado contra lo contratado—, porque es la
 * única que compara con un número que no sale de las compras. Las otras
 * cuatro dicen en qué se va la plata, a quién se le compra, cuánto tiene
 * factura y qué máquina va a costar dinero pronto.
 *
 * Las gráficas son SVG y barras de CSS, sin librerías, como la de Finanzas.
 */
@Component({
  selector: 'app-purchases-dashboard',
  imports: [ReactiveFormsModule, RouterLink, PageHeader],
  template: `
    <app-page-header
      title="Tablero de compras"
      subtitle="En qué se va la plata, qué obra todavía deja algo, a quién se le compra, cuánto tiene factura y qué vence."
      [back]="{ label: 'Compras', link: companies.link('compras') }"
    >
      <a actions class="btn btn--ghost" [routerLink]="companies.link('equipos')">Equipos</a>
    </app-page-header>

    @if (error(); as mensaje) {
      <p class="alert" role="alert">{{ mensaje }}</p>
    }

    <div class="form-row" style="margin-bottom: 1rem">
      <label>
        Desde
        <input type="date" [formControl]="desde" (change)="cargar()" />
      </label>
      <label>
        Hasta
        <input type="date" [formControl]="hasta" (change)="cargar()" />
      </label>
    </div>

    @if (datos(); as d) {
      <!-- 1. En qué se va la plata y cuándo -->
      <section class="panel">
        <h2>Gasto por mes y clase</h2>
        @if (meses().length) {
          <ul class="leyenda">
            @for (k of d.by_month.kinds; track k.value) {
              <li>
                <span class="punto" [style.background]="color(k.value)"></span>
                {{ k.label }}
              </li>
            }
          </ul>
          <svg
            [attr.viewBox]="'0 0 ' + W + ' 250'"
            class="grafica"
            role="img"
            [attr.aria-label]="resumenMeses()"
          >
            @for (t of yTicks(); track t.y) {
              <line [attr.x1]="LEFT" [attr.x2]="W - RIGHT" [attr.y1]="t.y" [attr.y2]="t.y" class="reja" />
              <text [attr.x]="LEFT - 8" [attr.y]="t.y + 4" class="eje num">{{ t.label }}</text>
            }
            @for (m of meses(); track m.month; let i = $index) {
              @for (tramo of tramos(i); track tramo.kind) {
                <rect
                  [attr.x]="x(i) - anchoBarra() / 2"
                  [attr.y]="tramo.y"
                  [attr.width]="anchoBarra()"
                  [attr.height]="tramo.height"
                  [attr.fill]="color(tramo.kind)"
                >
                  <title>{{ pista(m.month, tramo) }}</title>
                </rect>
              }
              <text [attr.x]="x(i)" [attr.y]="BOTTOM + 20" class="eje medio">
                {{ etiquetaMes(m.month) }}
              </text>
            }
          </svg>
        } @else {
          <p class="empty">No hay compras en este rango.</p>
        }
      </section>

      <!-- 2. ¿Esta obra todavía deja algo? -->
      <section class="panel">
        <h2>Costo por obra contra el contrato</h2>
        <p class="muted">Solo compras. La nómina tiene su propia pantalla.</p>
        <ul class="barras">
          @for (o of d.by_project; track o.project) {
            <li>
              <span class="barras__nombre">{{ o.project_name }}</span>
              <span class="barras__pista">
                <span class="barras__valor" [style.width.%]="anchoPct(o.pct)"></span>
              </span>
              <span class="barras__cifra num">
                @if (gastado(o.purchases)) {
                  {{ dinero(o.purchases) }}
                } @else {
                  <span class="muted">Sin compras</span>
                }
              </span>
              <span class="barras__pct num">
                @if (!o.contract || o.contract === '0') {
                  <span class="muted">Sin contrato</span>
                } @else {
                  {{ porcentaje(o.pct) }} de {{ dinero(o.contract) }}
                }
              </span>
            </li>
          } @empty {
            <li class="empty">Todavía no hay obras.</li>
          }
        </ul>
      </section>

      <!-- 3. ¿A quién le compro? -->
      <section class="panel">
        <h2>Proveedores que más pesan</h2>
        <ul class="barras">
          @for (p of d.top_suppliers; track p.supplier) {
            <li>
              <span class="barras__nombre">{{ p.supplier_name }}</span>
              <span class="barras__pista">
                <span class="barras__valor" [style.width.%]="anchoProveedor(p.total)"></span>
              </span>
              <span class="barras__cifra num">{{ dinero(p.total) }}</span>
              <span class="barras__pct num">{{ compras(p.purchases) }}</span>
            </li>
          } @empty {
            <li class="empty">No hay compras en este rango.</li>
          }
        </ul>
      </section>

      <!-- 4. ¿Cuánto de esto es deducible? -->
      <section class="panel">
        <h2>Con factura contra con recibo</h2>
        <p class="muted">
          En obra se compra con recibo todos los días y eso no es un error. Lo que importa es
          saber qué parte del gasto respalda una declaración.
        </p>
        @if (d.documents.formal_pct) {
          <p class="cifra-grande">
            <strong>{{ porcentaje(d.documents.formal_pct) }}</strong>
            <span class="muted">del gasto tiene factura</span>
          </p>
          <div class="partido" role="img" [attr.aria-label]="resumenSoportes()">
            <span class="partido__formal" [style.width.%]="Number(d.documents.formal_pct)"></span>
          </div>
          <ul class="leyenda">
            <li>
              <span class="punto punto--formal"></span>
              Con factura: {{ dinero(d.documents.formal) }}
              <span class="muted">· {{ d.documents.purchases.formal }}</span>
            </li>
            <li>
              <span class="punto punto--informal"></span>
              Con recibo: {{ dinero(d.documents.informal) }}
              <span class="muted">· {{ d.documents.purchases.informal }}</span>
            </li>
          </ul>
        } @else {
          <p class="empty">No hay compras en este rango.</p>
        }
      </section>

      <!-- 5. ¿Qué máquina me va a costar dinero? -->
      <section class="panel">
        <h2>Equipos y lo que vence</h2>
        <div class="cifras">
          <div>
            <span class="cifras__n">{{ d.assets.in_use }}</span>
            <span class="muted">En uso</span>
          </div>
          <div>
            <span class="cifras__n">{{ d.assets.owned }}</span>
            <span class="muted">Propias</span>
          </div>
          <div>
            <span class="cifras__n">{{ d.assets.rented }}</span>
            <span class="muted">Alquiladas</span>
          </div>
          <div>
            <span class="cifras__n">{{ dinero(d.assets.owned_cost) }}</span>
            <span class="muted">Costo de las propias</span>
          </div>
        </div>
        <ul class="barras">
          @for (v of d.assets.due; track v.asset + v.type) {
            <li>
              <span class="barras__nombre">{{ v.asset_name }}</span>
              <span>{{ v.type_display }}</span>
              <span>{{ fecha(v.due_on) }}</span>
              @if (v.days_left < 0) {
                <span class="badge badge--danger">Vencido hace {{ -v.days_left }} días</span>
              } @else {
                <span class="badge">Faltan {{ v.days_left }} días</span>
              }
            </li>
          } @empty {
            <li class="empty">No hay nada por vencer.</li>
          }
        </ul>
      </section>
    } @else if (cargando()) {
      <p class="empty">Cargando…</p>
    }
  `,
  styles: `
    .grafica {
      width: 100%;
      height: auto;
    }
    .grafica .reja {
      stroke: var(--border, #d8dde3);
      stroke-width: 1;
    }
    .grafica .eje {
      font-size: 11px;
      fill: var(--muted, #6b7580);
      text-anchor: end;
    }
    .grafica .eje.medio {
      text-anchor: middle;
    }
    .leyenda {
      list-style: none;
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      margin: 0 0 0.5rem;
      padding: 0;
    }
    .punto {
      display: inline-block;
      width: 0.75rem;
      height: 0.75rem;
      border-radius: 2px;
      margin-right: 0.35rem;
      vertical-align: -1px;
    }
    .punto--formal {
      background: #2f6fb0;
    }
    .punto--informal {
      background: var(--border, #c7ced6);
    }
    .barras {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 0.4rem;
    }
    .barras li {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      align-items: center;
    }
    .barras__nombre {
      flex: 0 0 11rem;
      font-weight: 600;
    }
    .barras__pista {
      flex: 1 1 8rem;
      height: 0.6rem;
      border-radius: 3px;
      background: var(--border, #e6eaee);
      overflow: hidden;
    }
    .barras__valor {
      display: block;
      height: 100%;
      background: #2f6fb0;
    }
    .barras__cifra {
      flex: 0 0 9rem;
      text-align: right;
    }
    .barras__pct {
      flex: 0 0 11rem;
      text-align: right;
      color: var(--muted, #6b7580);
    }
    .cifra-grande {
      display: flex;
      align-items: baseline;
      gap: 0.5rem;
      margin: 0 0 0.35rem;
    }
    .cifra-grande strong {
      font-size: 1.6rem;
    }
    .partido {
      height: 0.9rem;
      border-radius: 3px;
      background: var(--border, #c7ced6);
      overflow: hidden;
      margin-bottom: 0.5rem;
    }
    .partido__formal {
      display: block;
      height: 100%;
      background: #2f6fb0;
    }
    .cifras {
      display: flex;
      flex-wrap: wrap;
      gap: 2rem;
      margin-bottom: 0.75rem;
    }
    .cifras div {
      display: flex;
      flex-direction: column;
    }
    .cifras__n {
      font-size: 1.4rem;
      font-weight: 700;
    }
  `,
})
export class PurchasesDashboard implements OnInit {
  private readonly fb = inject(FormBuilder);
  private readonly api = inject(PpeService);
  protected readonly companies = inject(CompanyService);
  private readonly i18n = inject(I18n);

  protected readonly W = W;
  protected readonly LEFT = LEFT;
  protected readonly RIGHT = RIGHT;
  protected readonly BOTTOM = BOTTOM;
  protected readonly Number = Number;

  protected readonly datos = signal<PurchasesOverview | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly cargando = signal(false);

  protected readonly desde = this.fb.nonNullable.control('');
  protected readonly hasta = this.fb.nonNullable.control('');

  protected readonly meses = computed(() => this.datos()?.by_month.months ?? []);

  /** El mes más caro manda la escala. Con uno solo, la barra llena el alto. */
  private readonly techo = computed(() =>
    Math.max(1, ...this.meses().map((m) => Number(m.total))),
  );

  private readonly paso = computed(() => (W - LEFT - RIGHT) / Math.max(1, this.meses().length));

  protected readonly anchoBarra = computed(() => Math.max(6, Math.min(48, this.paso() * 0.55)));

  protected readonly yTicks = computed(() =>
    [0, 1, 2, 3].map((n) => {
      const valor = (this.techo() * n) / 3;
      return { y: BOTTOM - (n / 3) * (BOTTOM - TOP), label: this.compacto(valor) };
    }),
  );

  private readonly mayorProveedor = computed(() =>
    Math.max(1, ...(this.datos()?.top_suppliers ?? []).map((p) => Number(p.total))),
  );

  protected readonly resumenMeses = computed(() => {
    const m = this.meses();
    if (!m.length) return 'Sin compras en este rango.';
    const total = m.reduce((suma, x) => suma + Number(x.total), 0);
    return `Gasto de ${this.etiquetaMes(m[0].month)} a ${this.etiquetaMes(m[m.length - 1].month)}: ${this.dinero(total)}`;
  });

  protected readonly resumenSoportes = computed(() => {
    const d = this.datos()?.documents;
    return d ? `Con factura ${d.formal_pct} %` : '';
  });

  ngOnInit(): void {
    this.cargar();
  }

  protected cargar(): void {
    this.cargando.set(true);
    this.error.set(null);
    this.api.overview(this.desde.value, this.hasta.value).subscribe({
      next: (d) => {
        this.datos.set(d);
        this.cargando.set(false);
      },
      error: (err: unknown) => {
        this.cargando.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  // ── la gráfica de meses ──

  protected x(indice: number): number {
    return LEFT + (indice + 0.5) * this.paso();
  }

  /** Las clases se apilan en el orden del servidor, de abajo hacia arriba. */
  protected tramos(indice: number): Tramo[] {
    const d = this.datos();
    const mes = this.meses()[indice];
    if (!d || !mes) return [];
    const alto = BOTTOM - TOP;
    let base = BOTTOM;
    const salida: Tramo[] = [];
    for (const clase of d.by_month.kinds) {
      const valor = Number(mes.by_kind[clase.value] ?? 0);
      if (!valor) continue;
      const altura = (valor / this.techo()) * alto;
      base -= altura;
      salida.push({ kind: clase.value, label: clase.label, y: base, height: altura, value: valor });
    }
    return salida;
  }

  /** El globo de la barra. Se arma en TS para que el nombre de la clase se
   *  traduzca: pegado a la cifra, el traductor del DOM no lo reconocería. */
  protected pista(mes: string, tramo: Tramo): string {
    return `${this.etiquetaMes(mes)} · ${this.i18n.t(tramo.label)}: ${this.dinero(tramo.value)}`;
  }

  /** «86,8 %» en español y «86.8 %» en inglés: el separador no es decorativo. */
  protected porcentaje(valor: string | null): string {
    if (valor === null) return '—';
    const n = Number(valor);
    if (Number.isNaN(n)) return valor;
    return `${new Intl.NumberFormat(this.i18n.lang() === 'en' ? 'en-US' : 'es-US', {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    }).format(n)} %`;
  }

  protected compras(cuantas: number): string {
    return `${cuantas} ${this.i18n.t(cuantas === 1 ? 'compra' : 'compras')}`;
  }

  protected gastado(total: string): boolean {
    return Number(total) > 0;
  }

  protected color(clase: PurchaseKind): string {
    return COLOR[clase] ?? '#8a949e';
  }

  protected etiquetaMes(iso: string): string {
    const [y, m] = iso.split('-').map(Number);
    // Año de cuatro cifras: «nov 26» se lee como el 26 de noviembre.
    return new Intl.DateTimeFormat(this.i18n.lang() === 'en' ? 'en-US' : 'es-US', {
      month: 'short',
      year: 'numeric',
    }).format(new Date(y, m - 1, 15));
  }

  // ── las barras ──

  /** Por encima del 100 % la barra se queda llena: ya no cabe más obra. */
  protected anchoPct(pct: string | null): number {
    return pct === null ? 0 : Math.min(100, Number(pct));
  }

  protected anchoProveedor(total: string): number {
    return (Number(total) / this.mayorProveedor()) * 100;
  }

  // ── presentación ──

  protected fecha(iso: string): string {
    return fechaCorta(iso);
  }

  protected dinero(valor: number | string): string {
    return formatMoney(String(valor), this.datos()?.currency ?? this.companies.current()?.currency ?? '');
  }

  private compacto(valor: number): string {
    return new Intl.NumberFormat(this.i18n.lang() === 'en' ? 'en-US' : 'es-US', {
      notation: 'compact',
      maximumFractionDigits: 1,
    }).format(valor);
  }
}
