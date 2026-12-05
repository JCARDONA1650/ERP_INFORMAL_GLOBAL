import { DatePipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { AdminService } from '../../core/billing/admin.service';
import { AdminSubscription, Overview } from '../../core/billing/billing.models';
import { apiErrorMessage } from '../../core/util/http-error';
import { PageHeader } from '../../shared/page-header/page-header';

@Component({
  selector: 'app-admin-overview',
  imports: [RouterLink, DatePipe, PageHeader],
  template: `
    <app-page-header
      title="Resumen de la plataforma"
      subtitle="Empresas, planes y lo que está por vencer."
    />

    @if (error()) {
      <p class="alert">{{ error() }}</p>
    }

    @if (data(); as d) {
      <div class="cards">
        <div class="card">
          <span class="card__label">Empresas activas</span>
          <strong class="card__value">{{ d.companies.active }}</strong>
          <small class="muted">{{ d.companies.total }} en total</small>
        </div>
        <div class="card">
          <span class="card__label">Colombia</span>
          <strong class="card__value">{{ d.companies.by_country['CO'] ?? 0 }}</strong>
        </div>
        <div class="card">
          <span class="card__label">Estados Unidos</span>
          <strong class="card__value">{{ d.companies.by_country['US'] ?? 0 }}</strong>
        </div>
        <div class="card">
          <span class="card__label">Suscripciones vigentes</span>
          <strong class="card__value">{{ d.subscriptions.live }}</strong>
          <small class="muted">{{ d.plans.active }} planes activos</small>
        </div>
      </div>

      <h2 class="admin-section">Vencen en los próximos 30 días</h2>
      @if (d.subscriptions.expiring_soon.length) {
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Empresa</th>
                <th>Plan</th>
                <th>Vence</th>
                <th>Faltan</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              @for (s of d.subscriptions.expiring_soon; track s.id) {
                <tr>
                  <td>{{ s.company_slug }}</td>
                  <td>{{ s.plan_name }}</td>
                  <td>{{ s.end_date | date: 'dd/MM/yyyy' }}</td>
                  <td>{{ dias(s) }}</td>
                  <td>
                    <a class="btn btn--ghost btn--sm" routerLink="/_admin/empresas">Gestionar</a>
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      } @else {
        <p class="empty">Nada por vencer en los próximos 30 días.</p>
      }

      <h2 class="admin-section">Bloqueadas por vencimiento</h2>
      @if (d.subscriptions.expired.length) {
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Empresa</th>
                <th>Plan</th>
                <th>Venció</th>
                <th>Estado</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              @for (s of d.subscriptions.expired; track s.id) {
                <tr>
                  <td>{{ s.company_slug }}</td>
                  <td>{{ s.plan_name }}</td>
                  <td>{{ s.end_date | date: 'dd/MM/yyyy' }}</td>
                  <td><span class="badge badge--danger">{{ estado(s) }}</span></td>
                  <td>
                    <a class="btn btn--ghost btn--sm" routerLink="/_admin/empresas">Reactivar</a>
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      } @else {
        <p class="empty">Ninguna empresa bloqueada.</p>
      }
    } @else if (!error()) {
      <p class="muted">Cargando…</p>
    }
  `,
  styles: `
    .admin-section {
      margin: 28px 0 12px;
      font-size: 16px;
    }
    .card__label {
      font-size: 12px;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .card__value {
      display: block;
      font-size: 28px;
      line-height: 1.2;
    }
    .badge--danger {
      border-color: var(--danger);
      color: var(--danger);
    }
  `,
})
export class AdminOverview implements OnInit {
  private readonly api = inject(AdminService);

  protected readonly data = signal<Overview | null>(null);
  protected readonly error = signal<string | null>(null);

  ngOnInit(): void {
    this.api.overview().subscribe({
      next: (d) => this.data.set(d),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  protected dias(s: AdminSubscription): string {
    if (s.days_left === 0) return 'hoy';
    return `${s.days_left} día${s.days_left === 1 ? '' : 's'}`;
  }

  protected estado(s: AdminSubscription): string {
    return s.status === 'suspended' ? 'Suspendida' : 'Vencida';
  }
}
