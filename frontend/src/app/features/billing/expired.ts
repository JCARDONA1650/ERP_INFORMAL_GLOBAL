import { DatePipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { AuthService } from '../../core/auth/auth.service';
import { BillingService } from '../../core/billing/billing.service';
import { BillingStatus } from '../../core/billing/billing.models';
import { CompanyService } from '../../core/tenant/company.service';
import { AppFooter } from '../../shared/footer/app-footer';
import { Logo } from '../../shared/logo/logo';

/**
 * Pantalla que se muestra cuando la empresa tiene el plan vencido o suspendido.
 *
 * Lo importante aquí no es el aviso sino la tranquilidad: la persona que la ve
 * casi nunca puede resolverlo por su cuenta, así que lo que necesita saber es que
 * no ha perdido nada y a quién acudir.
 */
@Component({
  selector: 'app-plan-expired',
  imports: [RouterLink, Logo, AppFooter, DatePipe],
  template: `
    <div class="expired">
      <main class="expired__card">
        <h1 class="brand-row"><app-logo [size]="36" />ERP INFORMAL <span>GLOBAL</span></h1>

        <h2>El acceso está bloqueado</h2>
        @if (suspendida()) {
          <p>
            La suscripción de <strong>{{ companyName() }}</strong> está
            <strong>suspendida</strong>, así que la aplicación queda en pausa. No es
            una fecha vencida: alguien la suspendió desde el panel de la plataforma.
          </p>
        } @else {
          <p>
            El plan de <strong>{{ companyName() }}</strong> no está vigente, así que la
            aplicación queda en pausa.
          </p>
        }

        @if (detalle(); as d) {
          <dl class="expired__facts">
            @if (d.plan) {
              <div>
                <dt>Plan</dt>
                <dd>{{ d.plan.name }}</dd>
              </div>
            }
            @if (d.subscription) {
              <div>
                <dt>{{ suspendida() ? 'Vigente hasta' : 'Venció el' }}</dt>
                <dd>{{ d.subscription.end_date | date: 'dd/MM/yyyy' }}</dd>
              </div>
              <div>
                <dt>Estado</dt>
                <dd>{{ suspendida() ? 'Suspendida' : 'Vencida' }}</dd>
              </div>
            }
          </dl>
        }

        <p class="expired__calm">
          <strong>Tus datos están intactos.</strong> Nada se ha borrado: en cuanto se
          reactive la suscripción, todo vuelve tal como estaba.
        </p>
        <p class="muted">
          Contacta al administrador de la plataforma para reactivarlo.
        </p>

        <div class="expired__actions">
          <a class="btn btn--ghost" routerLink="/empresas">Ver mis empresas</a>
          <button class="btn btn--ghost" type="button" (click)="logout()">Cerrar sesión</button>
        </div>
      </main>
      <app-footer />
    </div>
  `,
  styles: `
    .expired {
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 16px;
      padding: 24px;
    }
    .expired__card {
      width: 100%;
      max-width: 540px;
      display: flex;
      flex-direction: column;
      gap: 14px;
      padding: 28px;
      border: 1px solid var(--danger);
      border-radius: var(--radius);
      background: var(--surface);
    }
    .expired__card h2 {
      margin: 0;
      color: var(--danger);
      font-size: 20px;
    }
    .expired__card p {
      margin: 0;
    }
    .expired__facts {
      display: flex;
      flex-wrap: wrap;
      gap: 24px;
      margin: 4px 0;
    }
    .expired__facts dt {
      font-size: 12px;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .expired__facts dd {
      margin: 2px 0 0;
      font-weight: 700;
    }
    .expired__calm {
      padding: 12px 14px;
      border-radius: 10px;
      background: var(--surface-2);
    }
    .expired__actions {
      display: flex;
      gap: 8px;
      margin-top: 6px;
    }
  `,
})
export class PlanExpired implements OnInit {
  private readonly api = inject(BillingService);
  private readonly auth = inject(AuthService);
  private readonly companies = inject(CompanyService);

  protected readonly detalle = signal<BillingStatus | null>(null);

  /** Suspendida a mano, o vencida por fecha: no se explican igual. */
  protected readonly suspendida = computed(
    () => this.detalle()?.subscription?.status === 'suspended',
  );

  ngOnInit(): void {
    // «Mi plan» es lo único que el servidor sigue respondiendo con el plan
    // vencido, justamente para poder explicar el bloqueo.
    this.api.status().subscribe({
      next: (d) => this.detalle.set(d),
      error: () => undefined,
    });
  }

  protected companyName(): string {
    return this.companies.current()?.name ?? this.companies.slug();
  }

  protected logout(): void {
    this.companies.clear();
    this.auth.logout();
  }
}
