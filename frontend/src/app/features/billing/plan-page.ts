import { DatePipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';

import { BillingService } from '../../core/billing/billing.service';
import { BillingStatus, PlanLimit } from '../../core/billing/billing.models';
import { PayrollRegime, REGIME_NAMES } from '../../core/payroll/payroll.service';
import { CompanyService } from '../../core/tenant/company.service';
import { apiErrorMessage } from '../../core/util/http-error';
import { formatMoney } from '../../core/util/money';
import { PageHeader } from '../../shared/page-header/page-header';
import { I18n } from '../../core/i18n/i18n.service';
import { fechaCorta } from '../../core/util/fecha';

/** A partir de cuántos días antes del vencimiento se avisa en pantalla. */
const AVISO_DIAS = 30;

@Component({
  selector: 'app-plan-page',
  imports: [DatePipe, PageHeader],
  template: `
    <app-page-header
      title="Mi plan"
      subtitle="Qué incluye tu plan, cuánto llevas usado y hasta cuándo está vigente."
    />

    @if (error()) {
      <p class="alert">{{ error() }}</p>
    } @else if (status(); as s) {
      @if (!s.has_plan) {
        <p class="empty">
          Esta empresa todavía no tiene un plan asignado. Mientras tanto puedes trabajar
          sin límites; el administrador de la plataforma te asignará uno.
        </p>
      } @else {
        <!-- Aviso de vencimiento: cuanto más cerca, más fuerte -->
        @if (aviso(); as a) {
          <p class="alert" [class.alert--warn]="a.nivel === 'warning'">{{ a.texto }}</p>
        }

        <section class="plan-card">
          <div>
            <h2>{{ s.plan?.name }}</h2>
            @if (s.plan?.description) {
              <p class="muted">{{ s.plan?.description }}</p>
            }
          </div>
          <dl class="plan-facts">
            <div>
              <dt>Estado</dt>
              <dd>{{ estado() }}</dd>
            </div>
            <div>
              <dt>Vence</dt>
              <dd>{{ s.subscription?.end_date | date: 'dd/MM/yyyy' }}</dd>
            </div>
            @if (s.subscription?.price_amount) {
              <div>
                <dt>Precio contratado</dt>
                <dd>
                  {{ precio() }} / {{ s.subscription?.interval === 'yearly' ? 'año' : 'mes' }}
                  <!-- «año» y «mes» son nodos de texto propios: el diccionario los traduce. -->
                  <small class="muted">
                    El del día en que se contrató. Si el plan sube de precio, esta
                    suscripción sigue con el suyo hasta que se renueve.
                  </small>
                </dd>
              </div>
            }
          </dl>
        </section>

        <h2 class="plan-section">Uso</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Concepto</th>
                <th>Usado</th>
                <th>Incluido</th>
                <th>Disponible</th>
              </tr>
            </thead>
            <tbody>
              @for (l of s.limits ?? []; track l.limit) {
                <tr [class.is-full]="lleno(l)">
                  <td>{{ l.label }}</td>
                  <td>{{ l.used }}</td>
                  <td>{{ l.allowed === null ? 'Sin tope' : l.allowed }}</td>
                  <td>{{ disponible(l) }}</td>
                </tr>
              }
            </tbody>
          </table>
        </div>

        <h2 class="plan-section">Nómina</h2>
        <p class="muted">
          <span>Regímenes de liquidación incluidos:</span> {{ regimenes() }}
        </p>
      }
    } @else {
      <p class="muted">Cargando…</p>
    }
  `,
  styles: `
    .plan-card {
      display: flex;
      flex-wrap: wrap;
      gap: 24px;
      justify-content: space-between;
      padding: 20px;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      background: var(--surface);
    }
    .plan-card h2 {
      margin: 0 0 4px;
    }
    .plan-facts {
      display: flex;
      flex-wrap: wrap;
      gap: 28px;
      margin: 0;
    }
    .plan-facts dt {
      font-size: 12px;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .plan-facts dd {
      margin: 2px 0 0;
      font-weight: 700;
    }
    .plan-section {
      margin: 28px 0 12px;
      font-size: 16px;
    }
    tr.is-full td {
      color: var(--danger);
      font-weight: 600;
    }
    .alert--warn {
      border-color: rgba(201, 168, 76, 0.5);
      color: var(--accent);
      background: rgba(201, 168, 76, 0.1);
    }
  `,
})
export class PlanPage implements OnInit {
  private readonly api = inject(BillingService);
  private readonly i18n = inject(I18n);
  private readonly companies = inject(CompanyService);

  protected readonly status = signal<BillingStatus | null>(null);
  protected readonly error = signal<string | null>(null);

  ngOnInit(): void {
    this.api.status().subscribe({
      next: (data) => this.status.set(data),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  protected readonly estado = computed(() => {
    const s = this.status()?.subscription;
    if (!s) return '—';
    if (s.status === 'suspended') return 'Suspendido';
    if (s.status === 'cancelled') return 'Cancelado';
    if (s.in_grace) return 'Vencido (en periodo de gracia)';
    if (!s.is_live) return 'Vencido';
    return s.status === 'trial' ? 'En prueba' : 'Activo';
  });

  protected readonly precio = computed(() => {
    const s = this.status()?.subscription;
    if (!s?.price_amount) return '';
    return formatMoney(s.price_amount, s.price_currency ?? this.companies.current()?.currency ?? '');
  });

  protected readonly regimenes = computed(() => {
    // Leer el idioma hace que la lista se rehaga al cambiarlo: los nombres se
    // unen con « · » y el traductor, que compara textos enteros, no los vería.
    this.i18n.lang();
    const lista = this.status()?.plan?.regimes ?? [];
    return lista.map((r) => this.i18n.t(REGIME_NAMES[r as PayrollRegime] ?? r)).join(' · ') || '—';
  });

  /** Aviso en pantalla según lo que falte para el vencimiento. */
  protected readonly aviso = computed<{ texto: string; nivel: 'warning' | 'danger' } | null>(() => {
    const s = this.status()?.subscription;
    if (!s) return null;
    if (s.status === 'suspended') {
      return { texto: 'Tu plan está suspendido. Contacta al administrador de la plataforma.', nivel: 'danger' };
    }
    if (!s.is_live) {
      return { texto: `Tu plan venció el ${fechaCorta(s.end_date)}. El acceso está bloqueado hasta que se reactive.`, nivel: 'danger' };
    }
    if (s.in_grace) {
      return {
        texto: `Tu plan venció el ${fechaCorta(s.end_date)}. Estás en el periodo de gracia: renueva para no perder el acceso.`,
        nivel: 'danger',
      };
    }
    if (s.days_left <= AVISO_DIAS) {
      const cuando = s.days_left === 0 ? 'hoy' : `en ${s.days_left} día${s.days_left === 1 ? '' : 's'}`;
      return { texto: `Tu plan vence ${cuando} (${fechaCorta(s.end_date)}).`, nivel: 'warning' };
    }
    return null;
  });

  protected lleno(limite: PlanLimit): boolean {
    return limite.allowed !== null && limite.used >= limite.allowed;
  }

  protected disponible(limite: PlanLimit): string {
    if (limite.allowed === null) return '—';
    return String(Math.max(0, limite.allowed - limite.used));
  }
}
