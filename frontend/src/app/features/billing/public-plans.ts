import { ChangeDetectionStrategy, Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { PlanCountry, PublicPlan, PublicPlansService } from '../../core/billing/public-plans.service';
import { I18n } from '../../core/i18n/i18n.service';
import { formatMoney } from '../../core/util/money';
import { CONTACTO, correoUrl, whatsappUrl } from '../../core/config/contacto';
import { AppFooter } from '../../shared/footer/app-footer';
import { LangSwitch } from '../../shared/lang-switch/lang-switch';
import { Logo } from '../../shared/logo/logo';

/**
 * Los planes, públicos: la única pantalla que mira alguien de fuera.
 *
 * Lleva la **tarifa de lista** y qué hace cada plan, que es lo que deja a
 * alguien saber si le sirve sin tener que preguntar. El anual son diez meses:
 * se pagan diez y se usan doce. Quien se decide nos escribe —por WhatsApp o
 * por correo—: no hay pasarela de pago, y la empresa, sus usuarios y la
 * vigencia los damos de alta nosotros.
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

        <div class="planes__periodo" role="group" aria-label="Periodicidad del pago">
          <button
            type="button"
            [class.es-activo]="!anual()"
            (click)="verMensual()"
          >
            Pago mensual
          </button>
          <button
            type="button"
            [class.es-activo]="anual()"
            (click)="verAnual()"
          >
            Pago anual
            <span class="planes__regalo">2 meses gratis</span>
          </button>
        </div>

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

                  @if (plan.price; as precio) {
                    <p class="plan__precio">
                      <strong>{{ importe(plan) }}</strong>
                      <span class="muted">{{ anual() ? 'al año' : 'al mes' }}</span>
                    </p>
                    @if (anual()) {
                      <p class="muted plan__ahorro">
                        Equivale a {{ mensualDelAnual(plan) }} al mes: te ahorras
                        {{ ahorro(plan) }}.
                      </p>
                    } @else {
                      <p class="muted plan__ahorro">
                        {{ importeAnual(plan) }} al año: dos meses de regalo.
                      </p>
                    }
                  } @else {
                    <p class="plan__precio"><strong>Consultar</strong></p>
                  }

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

                  <a
                    class="btn btn--ghost btn--sm plan__pedir"
                    [href]="whatsappDel(plan)"
                    target="_blank"
                    rel="noopener"
                  >
                    Me interesa este plan
                  </a>
                </article>
              }
            </div>
          </section>
        }

        <section class="panel planes__contacto">
          <h2>Cómo se contrata</h2>
          <p>
            No hay pasarela de pago: escríbenos y nosotros damos de alta tu
            empresa, creamos los usuarios de cada rol y dejamos la vigencia del
            plan configurada. Tú entras y empiezas a trabajar.
          </p>
          <p class="muted">
            Los precios son la tarifa de lista por empresa, sin impuestos, y no
            dependen de cuántas personas marquen: lo que cambia entre planes es
            el tope de obras, de personal y de nóminas al mes. Las cifras que ves
            en la demostración son de prueba y no son una
            oferta comercial.
          </p>

          <div class="planes__botones">
            <a class="btn btn--primary" [href]="whatsapp()" target="_blank" rel="noopener">
              Escribir por WhatsApp
            </a>
            <a class="btn btn--ghost" [href]="correo()">Escribir un correo</a>
          </div>
          <p class="muted planes__datos">
            WhatsApp {{ telefono }} · {{ direccionCorreo }}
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
    .planes__periodo {
      display: inline-flex;
      gap: 0.25rem;
      margin: 0 0 1.25rem;
      padding: 0.25rem;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: var(--surface);

      button {
        border: 0;
        border-radius: 999px;
        padding: 0.45rem 1rem;
        background: transparent;
        color: var(--muted);
        font: inherit;
        cursor: pointer;
      }

      button.es-activo {
        background: var(--accent);
        color: #1b1b1b;
        font-weight: 600;
      }
    }

    .planes__regalo {
      display: block;
      font-size: 0.7rem;
      line-height: 1.2;
    }

    .plan__precio {
      margin: 0.6rem 0 0.2rem;

      strong {
        font-size: 1.5rem;
        letter-spacing: -0.01em;
      }

      span {
        margin-left: 0.35rem;
        font-size: 0.85rem;
      }
    }

    .plan__ahorro {
      margin: 0 0 0.8rem;
      font-size: 0.8rem;
    }

    .planes__botones {
      display: flex;
      flex-wrap: wrap;
      gap: 0.6rem;
      margin-top: 1rem;
    }

    .planes__datos {
      margin-top: 0.6rem;
      font-size: 0.85rem;
    }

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

    .plan__pedir {
      align-self: flex-start;
      margin-top: 0.8rem;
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
  private readonly i18n = inject(I18n);

  /**
   * El mensaje va escrito: quien escribe no tiene que explicar de dónde sale.
   *
   * Y va **en el idioma de la pantalla**. Antes se armaba una sola vez, en
   * español, aunque la página estuviera en inglés: alguien de Estados Unidos
   * leía la página entera en su idioma y el WhatsApp le salía en español.
   * Son `computed` para que cambien al cambiar de idioma, no solo al recargar.
   */
  protected readonly whatsapp = computed(() =>
    whatsappUrl(
      this.i18n.t(
        'Hola, vi los planes de ERP INFORMAL GLOBAL y quiero información para mi empresa.',
      ),
    ),
  );
  protected readonly correo = computed(() =>
    correoUrl(
      this.i18n.t('Información de planes · ERP INFORMAL GLOBAL'),
      // Línea a línea: el traductor normaliza los espacios, y traducir el
      // cuerpo entero de una vez devolvería un párrafo sin saltos de línea.
      [
        'Hola:',
        '',
        'Vi los planes y quiero información para mi empresa.',
        '',
        'Empresa:',
        'País:',
        'Número de obras:',
        'Número de trabajadores:',
      ]
        .map((linea) => this.i18n.t(linea))
        .join('\n'),
    ),
  );
  /**
   * Mensual o anual. Arranca en mensual: es la cifra pequeña, la que deja
   * seguir leyendo. El anual se enseña al lado, con lo que se ahorra.
   */
  protected readonly anual = signal(false);

  protected verMensual(): void {
    this.anual.set(false);
  }

  protected verAnual(): void {
    this.anual.set(true);
  }

  /**
   * El mensaje de cada tarjeta dice **qué plan** y **con qué pago**.
   *
   * El botón de abajo manda un mensaje igual para todos, y quien lo recibe
   * tiene que volver a preguntar lo primero: cuál y si mensual o anual. Son dos
   * mensajes más y un día perdido en algo que la pantalla ya sabía cuando se
   * pulsó.
   */
  protected whatsappDel(plan: PublicPlan): string {
    const periodo = this.anual() ? 'pago anual' : 'pago mensual';
    const precio = this.importe(plan);
    const cuanto = precio ? `, ${periodo} (${precio})` : `, ${periodo}`;
    return whatsappUrl(
      this.i18n.t(
        `Hola, me interesa el plan ${plan.name} de ERP INFORMAL GLOBAL${cuanto}. ` +
          'Quiero información para mi empresa.',
      ),
    );
  }

  protected importe(plan: PublicPlan): string {
    const precio = plan.price;
    if (!precio) return '';
    return formatMoney(this.anual() ? precio.yearly : precio.monthly, precio.currency);
  }

  protected importeAnual(plan: PublicPlan): string {
    return plan.price ? formatMoney(plan.price.yearly, plan.price.currency) : '';
  }

  /** Lo que sale el mes cuando se paga el año: la comparación que todo el mundo hace. */
  protected mensualDelAnual(plan: PublicPlan): string {
    const precio = plan.price;
    if (!precio) return '';
    return formatMoney(Number(precio.yearly) / 12, precio.currency);
  }

  protected ahorro(plan: PublicPlan): string {
    return plan.price ? formatMoney(plan.price.yearly_saving, plan.price.currency) : '';
  }

  protected readonly telefono = CONTACTO.whatsappNacional;
  protected readonly direccionCorreo = CONTACTO.correo;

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
