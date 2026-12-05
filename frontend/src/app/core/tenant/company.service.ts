import { Injectable, computed, inject, signal } from '@angular/core';

import { AuthService } from '../auth/auth.service';
import { Company, Role } from '../auth/auth.models';
import { I18n } from '../i18n/i18n.service';

/**
 * Empresa con la que se está trabajando.
 *
 * El slug viene de la URL (`/acme/nomina`), no de una preferencia guardada: así
 * un enlace compartido abre siempre la empresa correcta y abrir dos pestañas con
 * dos empresas distintas funciona sin pisarse.
 *
 * El rol es por empresa: la misma persona puede ser Administrador en una y
 * Supervisor en otra, de modo que el menú y los guards preguntan aquí.
 */
@Injectable({ providedIn: 'root' })
export class CompanyService {
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18n);
  private readonly _slug = signal<string>('');

  readonly slug = this._slug.asReadonly();

  /** Empresa activa, tomada de las que el usuario puede abrir. */
  readonly current = computed<Company | null>(() => {
    const slug = this._slug();
    return this.auth.user()?.companies?.find((c) => c.slug === slug) ?? null;
  });

  /** Empresas a las que el usuario tiene acceso. */
  readonly available = computed<Company[]>(() => this.auth.user()?.companies ?? []);

  /** Rol en la empresa activa. */
  readonly role = computed<Role | null>(() => this.current()?.role ?? null);

  select(slug: string): void {
    if (slug !== this._slug()) this._slug.set(slug);
    // Una empresa colombiana abre en español y una de Estados Unidos en inglés,
    // salvo que la persona ya haya elegido idioma por su cuenta.
    const language = this.current()?.language;
    if (language) this.i18n.useDefault(language, slug);
  }

  clear(): void {
    this._slug.set('');
  }

  /** ¿El usuario puede abrir esta empresa? */
  canOpen(slug: string): boolean {
    return this.available().some((c) => c.slug === slug);
  }

  /**
   * Enlace dentro de la empresa activa: `link('nomina', 3)` → `['/', 'acme', 'nomina', 3]`.
   * Las plantillas lo usan en `[routerLink]` para no repetir el slug en cada enlace.
   */
  link(...segments: readonly (string | number)[]): unknown[] {
    // Cada tramo va suelto: un 'proyectos/qr' entero se codificaría como
    // 'proyectos%2Fqr' y el enrutador no lo reconocería.
    const tramos = segments.flatMap((s): (string | number)[] =>
      typeof s === 'string' ? s.split('/').filter(Boolean) : [s],
    );
    return ['/', this._slug(), ...tramos];
  }

  /** El SuperAdmin pasa cualquier validación de rol. */
  hasAnyRole(roles: readonly Role[]): boolean {
    const role = this.role();
    if (!role) return false;
    return role === 'SuperAdmin' || roles.includes(role);
  }
}
