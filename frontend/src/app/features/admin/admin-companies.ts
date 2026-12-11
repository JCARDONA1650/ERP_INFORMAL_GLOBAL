import { DatePipe } from '@angular/common';
import { fechaCorta } from '../../core/util/fecha';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { AdminService } from '../../core/billing/admin.service';
import { AdminCompany, AdminUser, Plan } from '../../core/billing/billing.models';
import { apiErrorMessage } from '../../core/util/http-error';
import { formatMoney } from '../../core/util/money';
import { PageHeader } from '../../shared/page-header/page-header';

type Dialogo = 'crear' | 'plan' | 'renovar' | 'admins' | null;

@Component({
  selector: 'app-admin-companies',
  imports: [ReactiveFormsModule, DatePipe, PageHeader],
  template: `
    <app-page-header title="Empresas" subtitle="Clientes de la plataforma, su plan y su vigencia." />

    @if (error()) {
      <p class="alert">{{ error() }}</p>
    }
    @if (ok()) {
      <p class="alert alert--ok">{{ ok() }}</p>
    }

    <div class="toolbar">
      <button class="btn btn--primary" type="button" (click)="abrir('crear')">Nueva empresa</button>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Empresa</th>
            <th>País</th>
            <th>Plan</th>
            <th>Vigencia</th>
            <th>Uso</th>
            <th>Acciones</th>
          </tr>
        </thead>
        <tbody>
          @for (c of companies(); track c.slug) {
            <tr>
              <td>
                <strong>{{ c.name }}</strong>
                <small class="muted">
                  /{{ c.slug }} · {{ c.members }} {{ c.members === 1 ? 'usuario' : 'usuarios' }}
                </small>
                @if (!c.admins) {
                  <small class="sin-admin">Sin administrador: nadie puede entrar</small>
                }
              </td>
              <td>{{ c.country }} · {{ c.currency }}</td>
              <td>
                @if (c.subscription) {
                  {{ c.subscription.plan_name }}
                  @if (c.subscription.price_amount !== '0.00') {
                    <small class="muted">{{ precio(c) }}</small>
                  }
                } @else {
                  <span class="muted">Sin plan</span>
                }
              </td>
              <td>
                @if (c.subscription; as s) {
                  <span class="badge" [class.badge--danger]="!s.is_live">{{ vigencia(c) }}</span>
                } @else {
                  —
                }
              </td>
              <td class="usage">
                {{ c.usage['max_projects'] }} {{ c.usage['max_projects'] === 1 ? 'obra' : 'obras' }} ·
                {{ c.usage['max_employees_total'] }}
                {{ c.usage['max_employees_total'] === 1 ? 'trabajador' : 'trabajadores' }}
              </td>
              <td class="row-actions">
                <button
                  class="btn btn--sm"
                  [class.btn--primary]="!c.admins"
                  [class.btn--ghost]="c.admins"
                  type="button"
                  (click)="abrir('admins', c)"
                >
                  {{ c.admins ? 'Administradores' : 'Crear administrador' }}
                </button>
                <button class="btn btn--ghost btn--sm" type="button" (click)="abrir('plan', c)">
                  {{ c.subscription ? 'Cambiar plan' : 'Asignar plan' }}
                </button>
                @if (c.subscription) {
                  <button class="btn btn--ghost btn--sm" type="button" (click)="abrir('renovar', c)">
                    Renovar
                  </button>
                  @if (c.subscription.status === 'suspended') {
                    <button class="btn btn--primary btn--sm" type="button" (click)="reactivar(c)">
                      Reactivar
                    </button>
                  } @else {
                    <button class="btn btn--danger btn--sm" type="button" (click)="suspender(c)">
                      Suspender
                    </button>
                  }
                }
              </td>
            </tr>
          } @empty {
            <tr>
              <td colspan="6" class="empty">Todavía no hay empresas.</td>
            </tr>
          }
        </tbody>
      </table>
    </div>

    <!-- Nueva empresa -->
    @if (dialogo() === 'crear') {
      <form class="panel" data-dialogo [formGroup]="companyForm" (ngSubmit)="crearEmpresa()">
        <h2>Nueva empresa</h2>
        <div class="field">
          <label for="name">Nombre</label>
          <input id="name" formControlName="name" (input)="sugerirSlug()" />
        </div>
        <div class="field">
          <label for="slug">Identificador en la URL</label>
          <input id="slug" formControlName="slug" placeholder="mi-empresa" />
          <small class="muted">Aparecerá como /mi-empresa/inicio</small>
        </div>
        <div class="field">
          <label for="country">País</label>
          <select id="country" formControlName="country">
            <option value="CO">Colombia (COP)</option>
            <option value="US">Estados Unidos (USD)</option>
          </select>
        </div>
        @if (errorDialogo()) {
          <p class="alert alert--dialogo" role="alert">{{ errorDialogo() }}</p>
        }
        <div class="actions">
          <button class="btn btn--primary" type="submit" [disabled]="companyForm.invalid">Crear</button>
          <button class="btn btn--ghost" type="button" (click)="cerrar()">Cancelar</button>
        </div>
      </form>
    }

    <!-- Asignar o cambiar plan -->
    @if (dialogo() === 'plan' && seleccionada(); as c) {
      <form class="panel" data-dialogo [formGroup]="planForm" (ngSubmit)="asignarPlan()">
        <h2>Plan de {{ c.name }}</h2>
        <div class="field">
          <label for="plan">Plan</label>
          <select id="plan" formControlName="plan">
            @for (p of planesPara(c); track p.code) {
              <option [value]="p.code">{{ p.name }} ({{ p.code }})</option>
            }
          </select>
        </div>
        <div class="field">
          <label for="start">Inicio</label>
          <input id="start" type="date" formControlName="start_date" />
        </div>
        <div class="field">
          <label for="end">Vence</label>
          <input id="end" type="date" formControlName="end_date" />
        </div>
        <div class="field">
          <label for="grace">Días de gracia</label>
          <input id="grace" type="number" min="0" max="90" formControlName="grace_days" />
          <small class="muted">0 = el acceso se bloquea al día siguiente del vencimiento.</small>
        </div>
        @if (errorDialogo()) {
          <p class="alert alert--dialogo" role="alert">{{ errorDialogo() }}</p>
        }
        <div class="actions">
          <button class="btn btn--primary" type="submit" [disabled]="planForm.invalid">Guardar</button>
          <button class="btn btn--ghost" type="button" (click)="cerrar()">Cancelar</button>
        </div>
      </form>
    }

    <!-- Contraseña temporal recién generada: se muestra una sola vez -->
    @if (credencial(); as cred) {
      <section class="panel credencial" data-dialogo role="status">
        <h2>Contraseña temporal de {{ cred.username }}</h2>
        <p class="muted">
          Entrégala por un canal seguro. No se volverá a mostrar, y quien la reciba deberá
          cambiarla al ingresar.
        </p>
        <p><code class="credencial__clave">{{ cred.password }}</code></p>
        <div class="actions">
          <button class="btn btn--ghost btn--sm" type="button" (click)="copiarClave()">
            {{ copiada() ? 'Copiada' : 'Copiar' }}
          </button>
          <button class="btn btn--primary btn--sm" type="button" (click)="olvidarClave()">
            Listo, ya la anoté
          </button>
        </div>
      </section>
    }

    <!-- Administradores de la empresa -->
    @if (dialogo() === 'admins' && seleccionada(); as c) {
      <section class="panel" data-dialogo>
        <h2>Administradores de {{ c.name }}</h2>
        @if (admins().length) {
          <ul class="admins">
            @for (a of admins(); track a.id) {
              <li>
                <span>
                  <strong>{{ a.username }}</strong>
                  @if (a.first_name || a.last_name) {
                    <small class="muted">{{ a.first_name }} {{ a.last_name }}</small>
                  }
                  @if (!a.is_active) {
                    <small class="muted">Desactivado</small>
                  } @else if (a.must_change_password) {
                    <small class="muted">Aún no ha cambiado su contraseña temporal</small>
                  }
                </span>
                <button class="btn btn--ghost btn--sm" type="button" (click)="restablecer(c, a)">
                  Restablecer contraseña
                </button>
              </li>
            }
          </ul>
        } @else {
          <p class="alert">
            Esta empresa no tiene ningún Administrador: está creada y con plan, pero no puede
            entrar nadie. Crea el primero aquí; de ahí en adelante, él gestiona a los demás
            desde «Usuarios».
          </p>
        }

        <form [formGroup]="adminForm" (ngSubmit)="crearAdmin()">
          <h3>Nuevo administrador</h3>
          <div class="field">
            <label for="adm-username">Usuario</label>
            <input id="adm-username" formControlName="username" autocomplete="off" maxlength="150" />
            <small class="muted">Con el que inicia sesión. Es único en toda la plataforma.</small>
          </div>
          <div class="field">
            <label for="adm-nombre">Nombre</label>
            <input id="adm-nombre" formControlName="first_name" maxlength="150" />
          </div>
          <div class="field">
            <label for="adm-apellido">Apellido</label>
            <input id="adm-apellido" formControlName="last_name" maxlength="150" />
          </div>
          <div class="field">
            <label for="adm-correo">Correo (opcional)</label>
            <input id="adm-correo" type="email" formControlName="email" />
          </div>
          <p class="muted">Se generará una contraseña temporal que se mostrará una sola vez.</p>
          @if (errorDialogo()) {
            <p class="alert alert--dialogo" role="alert">{{ errorDialogo() }}</p>
          }
          <div class="actions">
            <button class="btn btn--primary" type="submit" [disabled]="adminForm.invalid">
              Crear administrador
            </button>
            <button class="btn btn--ghost" type="button" (click)="cerrar()">Cerrar</button>
          </div>
        </form>
      </section>
    }

    <!-- Renovar -->
    @if (dialogo() === 'renovar' && seleccionada(); as c) {
      <form class="panel" data-dialogo [formGroup]="renewForm" (ngSubmit)="renovar()">
        <h2>Renovar {{ c.name }}</h2>
        <p class="muted">Vence el {{ c.subscription?.end_date | date: 'dd/MM/yyyy' }}.</p>
        <div class="field">
          <label for="until">Nueva fecha de vencimiento</label>
          <input id="until" type="date" formControlName="until" />
        </div>
        @if (errorDialogo()) {
          <p class="alert alert--dialogo" role="alert">{{ errorDialogo() }}</p>
        }
        <div class="actions">
          <button class="btn btn--primary" type="submit" [disabled]="renewForm.invalid">Renovar</button>
          <button class="btn btn--ghost" type="button" (click)="cerrar()">Cancelar</button>
        </div>
      </form>
    }
  `,
  styles: `
    .toolbar {
      margin-bottom: 12px;
    }
    td small {
      display: block;
      font-size: 12px;
    }
    .usage {
      font-size: 13px;
      color: var(--muted);
    }
    .row-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .sin-admin {
      display: block;
      font-size: 12px;
      color: var(--danger);
    }
    .admins {
      list-style: none;
      margin: 0 0 20px;
      padding: 0;
      display: grid;
      gap: 8px;
    }
    .admins li {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding-bottom: 8px;
      border-bottom: 1px solid var(--border);
    }
    .admins small {
      display: block;
      font-size: 12px;
    }
    .credencial__clave {
      font-size: 18px;
      letter-spacing: 1px;
      user-select: all;
    }
    .panel h3 {
      margin: 0 0 12px;
      font-size: 14px;
    }
    .badge--danger {
      border-color: var(--danger);
      color: var(--danger);
    }
    .alert--dialogo {
      margin: 16px 0 0;
    }
    .alert--ok {
      border-color: rgba(201, 168, 76, 0.5);
      color: var(--accent);
      background: rgba(201, 168, 76, 0.1);
    }
    .panel {
      margin-top: 20px;
      padding: 20px;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      background: var(--surface);
      max-width: 460px;
    }
    .panel h2 {
      margin: 0 0 12px;
      font-size: 16px;
    }
    .actions {
      display: flex;
      gap: 8px;
      margin-top: 16px;
    }
  `,
})
export class AdminCompanies implements OnInit {
  private readonly api = inject(AdminService);
  private readonly fb = inject(FormBuilder);

  protected readonly companies = signal<AdminCompany[]>([]);
  protected readonly plans = signal<Plan[]>([]);
  protected readonly error = signal<string | null>(null);
  /**
   * El error de lo que se acaba de pulsar **dentro** del diálogo abierto.
   *
   * Iba al aviso de arriba, bajo el título «Empresas», que con la tabla de por
   * medio queda a setecientos píxeles de donde está el botón: el servidor
   * respondía «Ya existe un usuario con ese nombre», el aviso se pintaba, y
   * abajo no cambiaba nada. Parecía que el botón no hacía nada, y se vuelve a
   * pulsar hasta que alguien abre la pestaña de red.
   */
  protected readonly errorDialogo = signal<string | null>(null);
  protected readonly ok = signal<string | null>(null);
  protected readonly dialogo = signal<Dialogo>(null);
  protected readonly seleccionada = signal<AdminCompany | null>(null);

  protected readonly companyForm = this.fb.nonNullable.group({
    name: ['', Validators.required],
    slug: ['', Validators.required],
    country: ['CO' as 'CO' | 'US', Validators.required],
  });

  protected readonly planForm = this.fb.nonNullable.group({
    plan: ['', Validators.required],
    start_date: ['', Validators.required],
    end_date: ['', Validators.required],
    grace_days: [0],
  });

  protected readonly renewForm = this.fb.nonNullable.group({
    until: ['', Validators.required],
  });

  protected readonly admins = signal<AdminUser[]>([]);
  protected readonly credencial = signal<{ username: string; password: string } | null>(null);
  protected readonly copiada = signal(false);

  protected readonly adminForm = this.fb.nonNullable.group({
    username: ['', Validators.required],
    first_name: [''],
    last_name: [''],
    email: [''],
  });

  ngOnInit(): void {
    this.cargar();
    this.api.plans().subscribe({ next: (p) => this.plans.set(p) });
  }

  private cargar(): void {
    this.api.companies().subscribe({
      next: (c) => this.companies.set(c),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  /**
   * Propone el identificador a partir del nombre, mientras nadie lo haya
   * tecleado a mano: «Construcciones Andinas S.A.S.» → «construcciones-andinas».
   *
   * Se conserva el nombre entero mientras quepa en 40 caracteres, y se corta
   * por palabras si no cabe. Antes se quedaba siempre con las dos primeras, y
   * «Constructora QA Global» acababa en `/constructora-qa`, que no es la empresa:
   * ese identificador va en la URL de todos sus usuarios y después no se cambia.
   */
  protected sugerirSlug(): void {
    const slug = this.companyForm.controls.slug;
    if (slug.dirty) return;
    const palabras = (this.companyForm.controls.name.value ?? '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .split('-')
      .filter(Boolean);
    const propuesta: string[] = [];
    for (const palabra of palabras) {
      if (propuesta.length && [...propuesta, palabra].join('-').length > 40) break;
      propuesta.push(palabra);
    }
    slug.setValue(propuesta.join('-'), { emitEvent: false });
  }

  protected abrir(dialogo: Exclude<Dialogo, null>, company?: AdminCompany): void {
    this.error.set(null);
    this.errorDialogo.set(null);
    this.ok.set(null);
    this.seleccionada.set(company ?? null);
    this.dialogo.set(dialogo);
    // El formulario se abre debajo de la tabla: sin esto, en una lista larga
    // parece que el botón no hizo nada.
    setTimeout(() => {
      document.querySelector('[data-dialogo]')?.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
      });
    });

    if (dialogo === 'plan' && company) {
      const hoy = new Date().toISOString().slice(0, 10);
      const dentroDeUnMes = new Date();
      dentroDeUnMes.setMonth(dentroDeUnMes.getMonth() + 1);
      this.planForm.reset({
        plan: this.planesPara(company)[0]?.code ?? '',
        start_date: hoy,
        end_date: dentroDeUnMes.toISOString().slice(0, 10),
        grace_days: company.subscription?.grace_days ?? 0,
      });
    }
    if (dialogo === 'admins' && company) {
      this.admins.set([]);
      this.adminForm.reset({ username: '', first_name: '', last_name: '', email: '' });
      this.api.companyAdmins(company.slug).subscribe({
        next: (lista) => this.admins.set(lista),
        error: (err: unknown) => this.fallo(err),
      });
    }
    if (dialogo === 'renovar' && company?.subscription) {
      const siguiente = new Date(company.subscription.end_date);
      siguiente.setMonth(siguiente.getMonth() + 1);
      this.renewForm.reset({ until: siguiente.toISOString().slice(0, 10) });
    }
  }

  protected cerrar(): void {
    this.dialogo.set(null);
    this.seleccionada.set(null);
    this.errorDialogo.set(null);
  }

  /** Planes del país de la empresa, más los que valen para ambos. */
  protected planesPara(company: AdminCompany): Plan[] {
    return this.plans().filter((p) => p.active && (p.country === company.country || p.country === 'ALL'));
  }

  protected precio(company: AdminCompany): string {
    const s = company.subscription;
    if (!s) return '';
    const cada = s.interval === 'yearly' ? 'año' : 'mes';
    return `${formatMoney(s.price_amount, s.price_currency)} / ${cada}`;
  }

  protected vigencia(company: AdminCompany): string {
    const s = company.subscription;
    if (!s) return '—';
    if (s.status === 'suspended') return 'Suspendida';
    if (!s.is_live) return `Vencida el ${fechaCorta(s.end_date)}`;
    if (s.days_left === 0) return 'Vence hoy';
    return `${s.days_left} días (${fechaCorta(s.end_date)})`;
  }

  // ── acciones ──

  protected crearEmpresa(): void {
    this.api.createCompany(this.companyForm.getRawValue()).subscribe({
      next: (c) => this.hecho(`Empresa «${c.name}» creada.`),
      error: (err: unknown) => this.fallo(err),
    });
  }

  protected asignarPlan(): void {
    const company = this.seleccionada();
    if (!company) return;
    this.api.activate(company.slug, this.planForm.getRawValue()).subscribe({
      next: () => this.hecho(`Plan asignado a ${company.name}.`),
      error: (err: unknown) => this.fallo(err),
    });
  }

  protected renovar(): void {
    const company = this.seleccionada();
    if (!company) return;
    this.api.renew(company.slug, this.renewForm.getRawValue().until).subscribe({
      next: (s) => this.hecho(`${company.name} renovada hasta el ${s.end_date}.`),
      error: (err: unknown) => this.fallo(err),
    });
  }

  protected suspender(company: AdminCompany): void {
    // El nombre ya suele acabar en punto («S.A.S.»): no se le añade otro.
    const motivo = window.prompt(
      `¿Suspender el acceso de ${company.name}?\n\n` +
        'Toda la empresa deja de funcionar, incluida la marcación por QR. ' +
        'Sus datos no se tocan y vuelven al reactivarla.\n\nMotivo:',
    );
    if (motivo === null) return;
    this.api.suspend(company.slug, motivo).subscribe({
      next: () => this.hecho(`${company.name} suspendida.`),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  protected reactivar(company: AdminCompany): void {
    this.api.reactivate(company.slug).subscribe({
      next: () => this.hecho(`${company.name} reactivada.`),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  protected crearAdmin(): void {
    const company = this.seleccionada();
    if (!company) return;
    const datos = this.adminForm.getRawValue();
    this.api
      .createCompanyAdmin(company.slug, { ...datos, username: datos.username.trim() })
      .subscribe({
        next: (usuario) => {
          this.mostrarClave(usuario);
          this.hecho(`${usuario.username} ya es Administrador de ${company.name}.`);
        },
        error: (err: unknown) => this.fallo(err),
      });
  }

  protected restablecer(company: AdminCompany, usuario: AdminUser): void {
    if (
      !confirm(
        `¿Restablecer la contraseña de ${usuario.username}?\n\n` +
          'Se generará una temporal que tendrá que cambiar al ingresar, y la actual dejará de servir.',
      )
    ) {
      return;
    }
    this.api.resetCompanyAdminPassword(company.slug, usuario.id).subscribe({
      next: (res) => {
        this.mostrarClave(res);
        this.hecho(`Contraseña temporal nueva para ${res.username}.`);
      },
      error: (err: unknown) => this.fallo(err),
    });
  }

  /** La contraseña temporal se ve una sola vez: no se guarda en ninguna parte. */
  private mostrarClave(usuario: AdminUser): void {
    if (!usuario.temp_password) return;
    this.credencial.set({ username: usuario.username, password: usuario.temp_password });
    this.copiada.set(false);
  }

  protected async copiarClave(): Promise<void> {
    const cred = this.credencial();
    if (!cred) return;
    try {
      await navigator.clipboard.writeText(cred.password);
      this.copiada.set(true);
    } catch {
      this.copiada.set(false); // sin permiso de portapapeles: se copia a mano
    }
  }

  protected olvidarClave(): void {
    this.credencial.set(null);
    this.copiada.set(false);
  }

  /** El error va donde está mirando la persona: dentro del diálogo si hay uno. */
  private fallo(err: unknown): void {
    const mensaje = apiErrorMessage(err);
    if (this.dialogo() !== null) {
      this.errorDialogo.set(mensaje);
      return;
    }
    this.error.set(mensaje);
  }

  private hecho(mensaje: string): void {
    this.ok.set(mensaje);
    this.cerrar();
    this.cargar();
  }
}
