import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

/** Enlace de vuelta: «‹ Nómina» encima del título. */
export interface HeaderBack {
  label: string;
  link: unknown[];
}

/**
 * Cabecera de pantalla. Una sola, para que todas se vean igual.
 *
 * Tiene zonas fijas: la vuelta arriba, el título y su explicación a la
 * izquierda, y las acciones **en la misma fila**, alineadas a la derecha. Así
 * el botón principal de cada pantalla está siempre en el mismo sitio, y la
 * jerarquía se lee de un vistazo en vez de depender de lo que escribiera cada
 * plantilla.
 *
 *     <app-page-header title="Nómina" subtitle="Periodos de pago.">
 *       <button actions class="btn btn--primary">Nuevo periodo</button>
 *     </app-page-header>
 *
 * El contenido marcado con `meta` va debajo del subtítulo: distintivos de
 * estado, fechas, lo que describa *esta* pantalla y no la sección.
 */
@Component({
  selector: 'app-page-header',
  imports: [RouterLink],
  template: `
    <header class="page-header">
      @if (back(); as volver) {
        <nav class="page-header__back">
          <a [routerLink]="volver.link">‹ {{ volver.label }}</a>
        </nav>
      }

      <div class="page-header__row">
        <div class="page-header__main">
          <h1 class="page-header__title">{{ title() }}</h1>
          @if (subtitle()) {
            <p class="page-header__subtitle">{{ subtitle() }}</p>
          }
          <div class="page-header__meta"><ng-content select="[meta]" /></div>
        </div>
        <div class="page-header__actions"><ng-content select="[actions]" /></div>
      </div>
    </header>
  `,
  styles: `
    .page-header {
      position: sticky;
      top: 0;
      z-index: 5;
      margin: 0 0 1.5rem;
      padding: 0.2rem 0 0.9rem;
      background: var(--bg);
      border-bottom: 1px solid var(--border);
    }

    .page-header__back {
      margin-bottom: 0.4rem;
      font-size: 0.82rem;

      a {
        color: var(--muted);
        text-decoration: none;

        &:hover {
          color: var(--text);
        }
      }
    }

    .page-header__row {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 1rem;
      flex-wrap: wrap;
    }

    .page-header__title {
      margin: 0;
      font-size: 1.5rem;
      font-weight: 650;
      line-height: 1.2;
      letter-spacing: -0.01em;
    }

    .page-header__subtitle {
      margin: 0.4rem 0 0;
      max-width: 70ch;
      color: var(--muted);
      font-size: 0.9rem;
    }

    /* Vacío no ocupa: una pantalla sin distintivos no gana una fila en blanco. */
    .page-header__meta:not(:empty) {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.5rem;
      margin-top: 0.6rem;
    }

    .page-header__actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }

    @media (max-width: 720px) {
      .page-header__actions {
        width: 100%;
      }
    }
  `,
})
export class PageHeader {
  readonly title = input.required<string>();
  readonly subtitle = input('');
  readonly back = input<HeaderBack | null>(null);
}
