import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { AdminService } from '../../core/billing/admin.service';
import { Plan } from '../../core/billing/billing.models';
import { apiErrorMessage } from '../../core/util/http-error';
import { formatMoney } from '../../core/util/money';
import { PageHeader } from '../../shared/page-header/page-header';

const REGIMEN_NOMBRES: Record<string, string> = {
  informal: 'Informal',
  us_hourly: 'EE. UU. por hora',
  co_formal: 'Colombia legal',
  co_prima: 'Prima',
  co_cesantias: 'Cesantías',
  co_intereses: 'Intereses de cesantías',
  co_vacaciones: 'Vacaciones',
  co_liquidacion: 'Liquidación definitiva',
};

/** Columnas de límites que se muestran en la tabla, en orden. */
const LIMITES: { key: keyof Plan; label: string }[] = [
  { key: 'max_projects', label: 'Obras' },
  { key: 'max_supervisors', label: 'Superv.' },
  { key: 'max_admins', label: 'Admin' },
  { key: 'max_hr_users', label: 'RRHH' },
  { key: 'max_employees_total', label: 'Trabaj.' },
  { key: 'max_employees_per_project', label: 'Por obra' },
  { key: 'max_payrolls_per_month', label: 'Nóm./mes' },
];

@Component({
  selector: 'app-admin-plans',
  imports: [ReactiveFormsModule, PageHeader],
  template: `
    <app-page-header
      title="Planes"
      subtitle="Qué incluye cada plan y cuánto cuesta. Un mismo plan puede cotizarse en pesos y en dólares; la empresa paga en la moneda de su país."
    />

    @if (error()) {
      <p class="alert">{{ error() }}</p>
    }
    @if (ok()) {
      <p class="alert alert--ok">{{ ok() }}</p>
    }

    <div class="toolbar">
      <button class="btn btn--primary" type="button" (click)="nuevo()">Nuevo plan</button>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Plan</th>
            <th>País</th>
            @for (l of limites; track l.key) {
              <th>{{ l.label }}</th>
            }
            <th>Regímenes</th>
            <th>Precios</th>
            <th>Empresas</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          @for (p of plans(); track p.id) {
            <tr [class.is-off]="!p.active">
              <td>
                <strong>{{ p.name }}</strong>
                <small class="muted">{{ p.code }}</small>
              </td>
              <td>{{ p.country }}</td>
              @for (l of limites; track l.key) {
                <td>{{ tope(p, l.key) }}</td>
              }
              <td class="small">{{ regimenes(p) }}</td>
              <td class="small">
                @for (precio of p.prices; track precio.id) {
                  <span class="price">
                    {{ money(precio.amount, precio.currency) }}/{{ precio.interval === 'yearly' ? 'año' : 'mes' }}
                  </span>
                } @empty {
                  <span class="muted">Sin precio</span>
                }
              </td>
              <td>{{ p.companies }}</td>
              <td class="row-actions">
                <button class="btn btn--ghost btn--sm" type="button" (click)="abrirPrecio(p)">Precio</button>
                <button class="btn btn--ghost btn--sm" type="button" (click)="alternar(p)">
                  {{ p.active ? 'Desactivar' : 'Activar' }}
                </button>
              </td>
            </tr>
          } @empty {
            <tr>
              <td [attr.colspan]="limites.length + 6" class="empty">
                Todavía no hay planes. Puedes cargar el catálogo inicial con
                <code>manage.py seed_plans</code>.
              </td>
            </tr>
          }
        </tbody>
      </table>
    </div>

    @if (creando()) {
      <form class="panel" [formGroup]="planForm" (ngSubmit)="crear()">
        <h2>Nuevo plan</h2>
        <div class="grid">
          <div class="field">
            <label for="code">Código</label>
            <input id="code" formControlName="code" placeholder="co-basico" />
          </div>
          <div class="field">
            <label for="name">Nombre</label>
            <input id="name" formControlName="name" />
          </div>
          <div class="field">
            <label for="country">País</label>
            <select id="country" formControlName="country">
              <option value="CO">Colombia</option>
              <option value="US">Estados Unidos</option>
              <option value="ALL">Ambos</option>
            </select>
          </div>
          @for (l of limites; track l.key) {
            <div class="field">
              <label [attr.for]="l.key">{{ l.label }}</label>
              <input [id]="l.key" type="number" min="0" [formControlName]="l.key" />
            </div>
          }
        </div>
        <p class="muted">Deja un límite vacío para que sea «sin tope».</p>
        <div class="actions">
          <button class="btn btn--primary" type="submit" [disabled]="planForm.invalid">Crear</button>
          <button class="btn btn--ghost" type="button" (click)="creando.set(false)">Cancelar</button>
        </div>
      </form>
    }

    @if (conPrecio(); as p) {
      <form class="panel" [formGroup]="priceForm" (ngSubmit)="guardarPrecio()">
        <h2>Precio de {{ p.name }}</h2>
        <div class="field">
          <label for="currency">Moneda</label>
          <select id="currency" formControlName="currency" (change)="traerPrecio()">
            <option value="COP">COP — peso colombiano</option>
            <option value="USD">USD — dólar</option>
          </select>
        </div>
        <div class="field">
          <label for="interval">Periodicidad</label>
          <select id="interval" formControlName="interval" (change)="traerPrecio()">
            <option value="monthly">Mensual</option>
            <option value="yearly">Anual</option>
          </select>
        </div>
        <div class="field">
          <label for="amount">Importe</label>
          <input id="amount" type="number" min="0" step="0.01" formControlName="amount" />
        </div>
        <div class="actions">
          <button class="btn btn--primary" type="submit" [disabled]="priceForm.invalid">Guardar</button>
          <button class="btn btn--ghost" type="button" (click)="conPrecio.set(null)">Cancelar</button>
        </div>
      </form>
    }
  `,
  styles: `
    .toolbar {
      margin-bottom: 12px;
    }
    td small {
      display: block;
      font-size: 12px;
    }
    .small {
      font-size: 12px;
    }
    .price {
      display: block;
      white-space: nowrap;
    }
    tr.is-off {
      opacity: 0.55;
    }
    .row-actions {
      display: flex;
      gap: 6px;
    }
    .alert--ok {
      border-color: rgba(201, 168, 76, 0.5);
      color: var(--accent);
      background: rgba(201, 168, 76, 0.1);
    }
    .panel {
      margin-top: 20px;
      padding: 20px;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      background: var(--surface);
      max-width: 760px;
    }
    .panel h2 {
      margin: 0 0 12px;
      font-size: 16px;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 12px;
    }
    .actions {
      display: flex;
      gap: 8px;
      margin-top: 16px;
    }
  `,
})
export class AdminPlans implements OnInit {
  private readonly api = inject(AdminService);
  private readonly fb = inject(FormBuilder);

  protected readonly limites = LIMITES;
  protected readonly plans = signal<Plan[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly ok = signal<string | null>(null);
  protected readonly creando = signal(false);
  protected readonly conPrecio = signal<Plan | null>(null);

  protected readonly planForm = this.fb.group({
    code: ['', Validators.required],
    name: ['', Validators.required],
    country: ['CO', Validators.required],
    max_projects: [null as number | null],
    max_supervisors: [null as number | null],
    max_admins: [null as number | null],
    max_hr_users: [null as number | null],
    max_employees_total: [null as number | null],
    max_employees_per_project: [null as number | null],
    max_payrolls_per_month: [null as number | null],
  });

  protected readonly priceForm = this.fb.nonNullable.group({
    currency: ['COP', Validators.required],
    interval: ['monthly', Validators.required],
    amount: [0, Validators.required],
  });

  ngOnInit(): void {
    this.cargar();
  }

  private cargar(): void {
    this.api.plans().subscribe({
      next: (p) => this.plans.set(p),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  protected tope(plan: Plan, key: keyof Plan): string {
    const valor = plan[key];
    return valor === null || valor === undefined ? '∞' : String(valor);
  }

  protected regimenes(plan: Plan): string {
    const lista = plan.allowed_regimes.length ? plan.allowed_regimes : ['informal'];
    return lista.map((r) => REGIMEN_NOMBRES[r] ?? r).join(', ');
  }

  protected money(amount: string, currency: string): string {
    return formatMoney(amount, currency);
  }

  protected nuevo(): void {
    this.error.set(null);
    this.ok.set(null);
    this.planForm.reset({ country: 'CO' });
    this.creando.set(true);
  }

  protected crear(): void {
    this.api.createPlan(this.planForm.getRawValue() as Partial<Plan>).subscribe({
      next: (p) => {
        this.ok.set(`Plan «${p.name}» creado. Ahora cárgale su precio.`);
        this.creando.set(false);
        this.cargar();
      },
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  protected alternar(plan: Plan): void {
    this.api.updatePlan(plan.id, { active: !plan.active }).subscribe({
      next: () => this.cargar(),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  protected abrirPrecio(plan: Plan): void {
    this.error.set(null);
    this.ok.set(null);
    this.priceForm.reset({
      currency: plan.country === 'US' ? 'USD' : 'COP',
      interval: 'monthly',
      amount: 0,
    });
    this.conPrecio.set(plan);
    this.traerPrecio();
  }

  /**
   * Trae a la casilla el precio que el plan ya tiene en esa moneda e
   * intervalo. Se llama al abrir y cada vez que se cambia uno de los dos: sin
   * esto, cambiar de pesos a dólares dejaba el importe en pesos y guardarlo
   * ponía 450.000 dólares.
   */
  protected traerPrecio(): void {
    const plan = this.conPrecio();
    if (!plan) return;
    const { currency, interval } = this.priceForm.getRawValue();
    const actual = plan.prices?.find((p) => p.currency === currency && p.interval === interval);
    this.priceForm.patchValue({ amount: Number(actual?.amount ?? 0) }, { emitEvent: false });
  }

  protected guardarPrecio(): void {
    const plan = this.conPrecio();
    if (!plan) return;
    this.api.setPrice(plan.id, this.priceForm.getRawValue() as never).subscribe({
      next: () => {
        this.ok.set(`Precio guardado para «${plan.name}».`);
        this.conPrecio.set(null);
        this.cargar();
      },
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }
}
