import { Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { AuthService } from '../../core/auth/auth.service';
import { CompanyService } from '../../core/tenant/company.service';
import { AppFooter } from '../../shared/footer/app-footer';
import { Logo } from '../../shared/logo/logo';

const COUNTRY_NAMES: Record<string, string> = { CO: 'Colombia', US: 'Estados Unidos' };

/**
 * Elección de empresa tras iniciar sesión.
 *
 * Con una sola empresa no se muestra: se entra directo. Con varias, o cuando el
 * usuario pide «Cambiar de empresa», aquí se decide con cuál se trabaja.
 */
@Component({
  selector: 'app-company-picker',
  imports: [RouterLink, Logo, AppFooter],
  template: `
    <div class="picker">
      <main class="picker__card">
        <h1 class="brand-row"><app-logo [size]="36" />ERP INFORMAL <span>GLOBAL</span></h1>

        @if (sinAcceso()) {
          <p class="alert" role="alert">
            {{ avisoSinAcceso() }}
          </p>
        }

        @if (companies().length) {
          <p class="picker__lead">Elige la empresa con la que vas a trabajar.</p>
          <ul class="picker__list">
            @for (company of companies(); track company.slug) {
              <li>
                <a class="picker__item" [routerLink]="['/', company.slug]">
                  <span class="picker__name">{{ company.name }}</span>
                  <span class="picker__meta">
                    {{ countryName(company.country) }} · {{ company.currency }}
                    @if (company.role) {
                      · {{ company.role }}
                    }
                  </span>
                </a>
              </li>
            }
          </ul>
        } @else {
          <p class="picker__lead picker__lead--empty">
            Tu cuenta no tiene acceso a ninguna empresa. Pide al administrador que te
            asigne una, o vuelve a intentarlo cuando te confirmen el acceso.
          </p>
        }

        <button class="btn btn--ghost" type="button" (click)="logout()">Cerrar sesión</button>
      </main>
      <app-footer />
    </div>
  `,
  styles: `
    .picker {
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 16px;
      padding: 24px;
    }
    .picker__card {
      width: 100%;
      max-width: 520px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .picker__lead {
      margin: 0;
      color: var(--muted, #8a96a4);
      font-size: 14px;
    }
    .picker__lead--empty {
      line-height: 1.5;
    }
    .picker__list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .picker__item {
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding: 14px 16px;
      border: 1px solid rgba(201, 168, 76, 0.28);
      border-radius: 12px;
      text-decoration: none;
      color: inherit;
    }
    .picker__item:hover,
    .picker__item:focus-visible {
      border-color: rgba(201, 168, 76, 0.7);
    }
    .picker__name {
      font-weight: 700;
    }
    .picker__meta {
      font-size: 13px;
      color: var(--muted, #8a96a4);
    }
  `,
})
export class CompanyPicker {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly companyService = inject(CompanyService);

  /** Empresa que se pidió sin tener acceso, si se llegó aquí por eso. */
  /** Una sola frase: partida en dos trozos, el traductor no la reconoce. */
  protected readonly avisoSinAcceso = computed(
    () => `No tienes acceso a «${this.sinAcceso()}». Estas son tus empresas.`,
  );

  protected readonly sinAcceso = signal(
    inject(ActivatedRoute).snapshot.queryParamMap.get('sinAcceso') ?? '',
  );

  protected readonly companies = computed(() => this.companyService.available());

  constructor() {
    // Con una sola empresa no hay nada que elegir... salvo que se haya llegado
    // aquí por pedir otra: entonces hay que explicarlo antes de devolverlo.
    const only = this.companies();
    if (only.length === 1 && !this.sinAcceso()) {
      void this.router.navigate(['/', only[0].slug]);
    }
  }

  protected countryName(code: string): string {
    return COUNTRY_NAMES[code] ?? code;
  }

  protected logout(): void {
    this.companyService.clear();
    this.auth.logout();
  }
}
