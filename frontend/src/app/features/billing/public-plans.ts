import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { PlanCountry, PublicPlansService } from '../../core/billing/public-plans.service';
import { AppFooter } from '../../shared/footer/app-footer';
import { LangSwitch } from '../../shared/lang-switch/lang-switch';
import { Logo } from '../../shared/logo/logo';

/**
 * Los planes, públicos: la única pantalla que mira alguien de fuera.
 *
 * No lleva precios. La tarifa se acuerda al contratar y aquí se enseña **qué
 * hace cada plan**, que es lo que deja a alguien saber si le sirve. Quien se
 * decide nos escribe: la empresa, sus usuarios y la vigencia los damos de alta
 * nosotros.
 */
@Component({
  selector: 'app-public-plans',
  imports: [RouterLink, AppFooter, LangSwitch, Logo],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main class="planes">
      <header class="planes__cabecera">
        <div class="planes__marca">
          <app-logo [size]="44" />
          <div>
            <h1>Planes</h1>
            <p class="muted">Asistencia y nómina para empresas de construcción</p>
          </div>
        </div>
        <app-lang-switch />
      </header>

      @if (error()) {
        <p class="alert" role="alert">
          No se pudieron cargar los planes. Vuelve a intentarlo en un momento.
        </p>
      } @else if (cargando()) {
        <p class="muted">Cargando…</p>
      } @else {
        <p class="planes__intro">
          Cada país tiene sus planes, porque cambian la moneda y la forma de
          liquidar la nómina. Elige el tuyo y mira qué incluye.
        </p>

        @for (pais of paises(); track pais.country) {
          <section class="planes__pais" [attr.aria-label]="pais.country_name">
            <h2>
              {{ pais.country_name }}
              <span class="badge">Factura en {{ pais.currency }}</span>
            </h2>

            <div class="planes__rejilla">
              @for (plan of pais.plans; track plan.code) {
                <article class="panel plan">
                  <h3>{{ plan.name }}</h3>
                  <p class="muted">{{ plan.description }}</p>

                  <dl class="plan__topes">
                    @for (limite of plan.limits; track limite.label) {
                      <div>
                        <dt>{{ limite.label }}</dt>
                        <dd>{{ limite.value }}</dd>
                      </div>
                    }
                  </dl>

                  <h4>Liquida</h4>
                  <ul>
                    @for (regimen of plan.regimes; track regimen) {
                      <li>{{ regimen }}</li>
                    }
                  </ul>

                  @if (plan.functions.length) {
                    <h4>Incluye</h4>
                    <ul>
                      @for (funcion of plan.functions; track funcion) {
                        <li>{{ funcion }}</li>
                      }
                    </ul>
                  }
                </article>
              }
            </div>
          </section>
        }

        <section class="panel planes__contacto">
          <h2>Cómo se contrata</h2>
          <p>
            La tarifa se acuerda al contratar. Escríbenos y nosotros damos de
            alta tu empresa, creamos los usuarios de cada rol y dejamos la
            vigencia del plan configurada: tú entras y empiezas a trabajar.
          </p>
          <p class="muted">
            Las cifras que ves en la demostración son de prueba y no son una
            oferta comercial.
          </p>
        </section>
      }

      <p class="planes__volver">
        <a routerLink="/login">← Volver al ingreso</a>
        <a routerLink="/privacidad">Política de tratamiento de datos</a>
      </p>

      <app-footer />
    </main>
  `,
  styles: `
    .planes {
      max-width: 1040px;
      margin: 0 auto;
      padding: 1.5rem 1rem 0;
    }

    .planes__cabecera {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      flex-wrap: wrap;
      margin-bottom: 1rem;
    }

    .planes__marca {
      display: flex;
      align-items: center;
      gap: 0.75rem;

      h1 {
        margin: 0;
        font-size: 1.4rem;
      }

      p {
        margin: 0;
      }
    }

    .planes__intro {
      max-width: 60ch;
      line-height: 1.55;
    }

    .planes__pais h2 {
      display: flex;
      align-items: center;
      gap: 0.6rem;
      flex-wrap: wrap;
      margin: 1.75rem 0 0.75rem;
      font-size: 1.1rem;
      color: var(--accent);
    }

    .planes__rejilla {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 1rem;
    }

    .plan {
      display: flex;
      flex-direction: column;
      gap: 0.4rem;

      h3 {
        margin: 0;
        font-size: 1.05rem;
      }

      h4 {
        margin: 0.6rem 0 0.2rem;
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: var(--muted);
      }

      ul {
        margin: 0;
        padding-left: 1.1rem;
        line-height: 1.5;
      }
    }

    .plan__topes {
      margin: 0.5rem 0 0;
      display: grid;
      gap: 0.15rem;

      div {
        display: flex;
        justify-content: space-between;
        gap: 0.75rem;
        border-bottom: 1px solid var(--line, #e3e7ee);
        padding-bottom: 0.15rem;
      }

      dt {
        color: var(--muted);
      }

      dd {
        margin: 0;
        font-weight: 600;
      }
    }

    .planes__contacto {
      margin-top: 1.75rem;

      h2 {
        margin-top: 0;
        font-size: 1.1rem;
      }

      p {
        max-width: 65ch;
        line-height: 1.55;
      }
    }

    .planes__volver {
      display: flex;
      gap: 1.25rem;
      flex-wrap: wrap;
      margin: 1.5rem 0 0;
    }
  `,
})
export class PublicPlans implements OnInit {
  private readonly api = inject(PublicPlansService);

  protected readonly paises = signal<PlanCountry[]>([]);
  protected readonly cargando = signal(true);
  protected readonly error = signal(false);

  ngOnInit(): void {
    this.api.list().subscribe({
      next: (d) => {
        this.paises.set(d.countries);
        this.cargando.set(false);
      },
      error: () => {
        this.cargando.set(false);
        this.error.set(true);
      },
    });
  }
}
