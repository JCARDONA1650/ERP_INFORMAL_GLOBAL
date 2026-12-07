import { Component, input } from '@angular/core';

/**
 * El icono de cada entrada del menú.
 *
 * Son trazos, no imágenes: heredan el color del enlace, se ven nítidos a
 * cualquier tamaño y no añaden una dependencia por trece dibujos. Cuando el
 * menú está plegado son lo único que se ve, así que cada uno tiene que
 * distinguirse del resto de un vistazo.
 */
@Component({
  selector: 'app-nav-icon',
  template: `
    <svg
      viewBox="0 0 24 24"
      width="18"
      height="18"
      fill="none"
      stroke="currentColor"
      stroke-width="1.8"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      @switch (name()) {
        @case ('inicio') {
          <path d="M3 10.5 12 3l9 7.5" />
          <path d="M5 9.5V21h14V9.5" />
        }
        @case ('asistencia') {
          <circle cx="12" cy="12" r="8.5" />
          <path d="M12 7.5V12l3 2" />
        }
        @case ('marcar-asistido') {
          <circle cx="10" cy="8" r="3.5" />
          <path d="M3.5 20c0-3.6 2.9-6 6.5-6 1.2 0 2.3.3 3.2.8" />
          <path d="m15.5 17.5 2 2 3.5-4" />
        }
        @case ('proyectos') {
          <path d="M4 21V6l8-3v18" />
          <path d="M12 10h8v11" />
          <path d="M7.5 9v.01M7.5 13v.01M7.5 17v.01M16 14v.01M16 17.5v.01" />
        }
        @case ('qr') {
          <rect x="3.5" y="3.5" width="7" height="7" rx="1" />
          <rect x="13.5" y="3.5" width="7" height="7" rx="1" />
          <rect x="3.5" y="13.5" width="7" height="7" rx="1" />
          <path d="M14 14h2.5v2.5H14zM19 14v.01M14 19v.01M18 18.5v2M20.5 20.5v.01" />
        }
        @case ('nomina') {
          <rect x="2.5" y="6" width="19" height="12" rx="2" />
          <circle cx="12" cy="12" r="2.5" />
          <path d="M6 10v.01M18 14v.01" />
        }
        @case ('compras') {
          <path d="M3 4.5h2.2l2.3 10.5h9.4l2.1-7.5H6.2" />
          <circle cx="10" cy="19" r="1.4" />
          <circle cx="17" cy="19" r="1.4" />
        }
        @case ('equipos') {
          <path d="M3 18.5h12" />
          <circle cx="6" cy="18.5" r="2" />
          <circle cx="12" cy="18.5" r="2" />
          <path d="M4 16v-4h8v4" />
          <path d="M12 13l4-6 3 1-2 5" />
        }
        @case ('dotacion') {
          <path d="M3 16.5h18" />
          <path d="M5 16.5a7 7 0 0 1 14 0" />
          <path d="M10 10V5.5h4V10" />
        }
        @case ('proveedores') {
          <path d="M2.5 7.5h11v9h-11z" />
          <path d="M13.5 11h4l3 3v2.5h-7z" />
          <circle cx="7" cy="18.5" r="1.6" />
          <circle cx="17" cy="18.5" r="1.6" />
        }
        @case ('finanzas') {
          <path d="M3.5 20.5h17" />
          <path d="M6.5 17V11M11 17V5.5M15.5 17v-8M20 17v-4" />
        }
        @case ('reportes') {
          <path d="M6 3.5h7.5L19 9v11.5H6z" />
          <path d="M13.5 3.5V9H19" />
          <path d="M9 13h7M9 16.5h5" />
        }
        @case ('trabajadores') {
          <circle cx="9" cy="8" r="3.5" />
          <path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6" />
          <path d="M16.5 5.5a3.5 3.5 0 0 1 0 6.5M18 20c0-2.2-.7-4-1.9-5.2" />
        }
        @case ('usuarios') {
          <circle cx="12" cy="8" r="3.5" />
          <path d="M5 20c0-3.9 3.1-6.5 7-6.5s7 2.6 7 6.5" />
        }
        @case ('novedades') {
          <rect x="3.5" y="5" width="17" height="16" rx="2" />
          <path d="M3.5 10h17M8 3v4M16 3v4" />
          <path d="m9.5 15 1.8 1.8 3.4-3.6" />
        }
        @case ('membrete') {
          <rect x="4.5" y="3" width="15" height="18" rx="2" />
          <path d="M7.5 7h5" />
          <path d="M7.5 11.5h9M7.5 14.5h9M7.5 17.5h5" />
        }
        @case ('parametros') {
          <path d="M4 7h10M18 7h2M4 17h4M12 17h8" />
          <circle cx="16" cy="7" r="2.2" />
          <circle cx="10" cy="17" r="2.2" />
        }
        @case ('plan') {
          <path d="M3.5 7.5A2.5 2.5 0 0 1 6 5h6.5l8 8-7.5 7.5-8-8z" />
          <circle cx="9" cy="10" r="1.4" />
        }
        @default {
          <circle cx="12" cy="12" r="8" />
        }
      }
    </svg>
  `,
  styles: `
    :host {
      display: inline-flex;
      flex: 0 0 auto;
    }
  `,
})
export class NavIcon {
  readonly name = input.required<string>();
}
