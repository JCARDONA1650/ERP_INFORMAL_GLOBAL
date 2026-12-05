import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

import { AuthService } from '../../core/auth/auth.service';
import { CompanyService } from '../../core/tenant/company.service';
import { AppFooter } from '../../shared/footer/app-footer';
import { LangSwitch } from '../../shared/lang-switch/lang-switch';
import { NotificationsBell } from '../../shared/notifications-bell/notifications-bell';
import { Logo } from '../../shared/logo/logo';
import { NavIcon } from './nav-icon';
import { NAV_ITEMS } from './nav';

const MENU_PLEGADO = 'informal.menu.plegado';

@Component({
  selector: 'app-shell',
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    Logo,
    AppFooter,
    LangSwitch,
    NotificationsBell,
    NavIcon,
  ],
  templateUrl: './shell.html',
  styleUrl: './shell.scss',
})
export class Shell {
  private readonly auth = inject(AuthService);

  /** Menú a iconos. Se recuerda: quien lo pliega lo quiere plegado mañana. */
  protected readonly plegado = signal(this.leerPlegado());

  protected alternarMenu(): void {
    const nuevo = !this.plegado();
    this.plegado.set(nuevo);
    try {
      localStorage.setItem(MENU_PLEGADO, nuevo ? '1' : '0');
    } catch {
      /* sin almacenamiento: dura lo que la pestaña */
    }
  }

  private leerPlegado(): boolean {
    try {
      return localStorage.getItem(MENU_PLEGADO) === '1';
    } catch {
      return false;
    }
  }

  protected readonly companies = inject(CompanyService);
  protected readonly user = this.auth.user;
  protected readonly company = this.companies.current;
  protected readonly role = this.companies.role;
  protected readonly others = computed(() =>
    this.companies.available().filter((c) => c.slug !== this.companies.slug()),
  );
  protected readonly items = computed(() => {
    const pais = this.companies.current()?.country;
    return NAV_ITEMS.filter(
      (item) =>
        (item.roles.length === 0 || this.companies.hasAnyRole(item.roles)) &&
        (!item.countries || (pais !== undefined && item.countries.includes(pais))),
    );
  });

  protected logout(): void {
    this.auth.logout();
  }
}
