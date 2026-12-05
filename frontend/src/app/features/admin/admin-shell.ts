import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

import { AuthService } from '../../core/auth/auth.service';
import { AppFooter } from '../../shared/footer/app-footer';
import { Logo } from '../../shared/logo/logo';

/**
 * Panel de la plataforma. Vive fuera de cualquier empresa: desde aquí se crean
 * los planes y se activan las suscripciones de todos los clientes.
 */
@Component({
  selector: 'app-admin-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Logo, AppFooter],
  template: `
    <div class="admin">
      <header class="admin__top">
        <a class="brand-row" routerLink="/_admin">
          <app-logo [size]="28" />ERP INFORMAL <span>GLOBAL</span>
          <small>Plataforma</small>
        </a>
        <nav aria-label="Panel de la plataforma">
          <a routerLink="/_admin/resumen" routerLinkActive="is-active">Resumen</a>
          <a routerLink="/_admin/empresas" routerLinkActive="is-active">Empresas</a>
          <a routerLink="/_admin/planes" routerLinkActive="is-active">Planes</a>
        </nav>
        <div class="admin__actions">
          <strong>{{ user()?.full_name }}</strong>
          <a class="btn btn--ghost btn--sm" routerLink="/empresas">Ir a una empresa</a>
          <button class="btn btn--ghost btn--sm" type="button" (click)="logout()">Salir</button>
        </div>
      </header>

      <main class="admin__content">
        <router-outlet />
      </main>
      <app-footer />
    </div>
  `,
  styles: `
    .admin {
      min-height: 100vh;
      display: flex;
      flex-direction: column;
    }
    .admin__top {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 16px 24px;
      padding: 14px 24px;
      border-bottom: 1px solid var(--border);
      background: var(--surface);
    }
    /* El logo es un enlace: sin esto el navegador lo pinta morado y subrayado. */
    .admin__top .brand-row {
      color: var(--text);
      font-weight: 700;
      letter-spacing: 0.04em;
      text-decoration: none;
    }
    .admin__top .brand-row span {
      color: var(--accent);
    }
    .admin__top small {
      padding: 2px 8px;
      border: 1px solid var(--accent);
      border-radius: 999px;
      color: var(--accent);
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    .admin__top nav {
      display: flex;
      gap: 6px;
    }
    .admin__top nav a {
      padding: 6px 12px;
      border-radius: 8px;
      color: var(--muted);
      text-decoration: none;
      font-weight: 600;
    }
    .admin__top nav a.is-active,
    .admin__top nav a:hover {
      color: var(--text);
      background: var(--surface-2);
    }
    .admin__actions {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-left: auto;
    }
    .admin__content {
      flex: 1;
      padding: 24px;
      max-width: 1200px;
      width: 100%;
      margin: 0 auto;
    }
  `,
})
export class AdminShell {
  private readonly auth = inject(AuthService);
  protected readonly user = this.auth.user;

  protected logout(): void {
    this.auth.logout();
  }
}
