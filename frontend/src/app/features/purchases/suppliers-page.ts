import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';

import {
  PurchasesService,
  Supplier,
  SupplierBody,
} from '../../core/purchases/purchases.service';
import { CompanyService } from '../../core/tenant/company.service';
import { confirmador } from '../../core/util/confirmar';
import { apiErrorMessage } from '../../core/util/http-error';
import { PageHeader } from '../../shared/page-header/page-header';

/** Proveedores: a quién se le compra. No se borran, se desactivan. */
@Component({
  selector: 'app-suppliers-page',
  imports: [ReactiveFormsModule, PageHeader],
  template: `
    <app-page-header
      title="Proveedores"
      subtitle="A quién se le compra. No se borran: se desactivan, como las obras y los trabajadores."
    >
      <button actions class="btn btn--primary" type="button" (click)="nuevo()">
        Nuevo proveedor
      </button>
    </app-page-header>

    @if (error(); as mensaje) {
      <p class="alert" role="alert">{{ mensaje }}</p>
    }

    @if (editando()) {
      <form class="panel" [formGroup]="form" (submit)="guardar($event)">
        <h2>{{ form.controls.id.value ? 'Editar proveedor' : 'Nuevo proveedor' }}</h2>
        <div class="form-row">
          <label>
            {{ etiquetaDocumento() }}
            <input type="text" formControlName="tax_id" />
            @if (esColombia()) {
              <small class="muted">Con el dígito de verificación si lo tiene: 901555777-1.</small>
            }
          </label>
          <label class="form-row__grow">
            Razón social o nombre
            <input type="text" formControlName="name" />
          </label>
          <label>
            Contacto
            <input type="text" formControlName="contact_name" />
          </label>
          <label>
            Teléfono
            <input type="text" formControlName="phone" />
          </label>
          <label>
            Correo
            <input type="text" formControlName="email" />
          </label>
          <label>
            Ciudad o estado
            <input type="text" formControlName="city" />
          </label>
        </div>
        <div class="actions">
          <button class="btn btn--primary" type="submit" [disabled]="guardando()">Guardar</button>
          <button class="btn btn--ghost" type="button" (click)="cancelar()">Cancelar</button>
        </div>
      </form>
    }

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Proveedor</th><th>Documento</th><th>Contacto</th><th>Ciudad</th>
            <th class="num">Compras</th><th>Estado</th><th></th>
          </tr>
        </thead>
        <tbody>
          @for (p of proveedores(); track p.id) {
            <tr>
              <td>{{ p.name }}</td>
              <td>{{ p.tax_id }}</td>
              <td>
                {{ p.contact_name || '—' }}
                @if (p.phone) {
                  <small class="muted">{{ p.phone }}</small>
                }
              </td>
              <td>{{ p.city || '—' }}</td>
              <td class="num">{{ p.purchases }}</td>
              <td>
                @if (p.active) {
                  <span class="badge badge--ok">Activo</span>
                } @else {
                  <span class="badge">Inactivo</span>
                }
              </td>
              <td class="row-actions">
                <button class="btn btn--ghost btn--sm" type="button" (click)="editar(p)">
                  Editar
                </button>
                <button class="btn btn--ghost btn--sm" type="button" (click)="alternar(p)">
                  {{ p.active ? 'Desactivar' : 'Activar' }}
                </button>
              </td>
            </tr>
          } @empty {
            <tr>
              <td colspan="7" class="empty">
                {{ cargando() ? 'Cargando…' : 'Todavía no hay proveedores.' }}
              </td>
            </tr>
          }
        </tbody>
      </table>
    </div>
  `,
})
export class SuppliersPage implements OnInit {
  private readonly fb = inject(FormBuilder);
  /** `confirm`, en el idioma de la pantalla. */
  private readonly preguntar = confirmador();
  private readonly api = inject(PurchasesService);
  private readonly companies = inject(CompanyService);

  /** En Colombia se dice NIT; en Estados Unidos, EIN. Una etiqueta con las
   *  dos cosas a la vez no es de nadie. */
  protected readonly esColombia = computed(() => this.companies.current()?.country === 'CO');
  protected readonly etiquetaDocumento = computed(() =>
    this.esColombia() ? 'NIT o cédula' : 'EIN or SSN',
  );

  protected readonly proveedores = signal<Supplier[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly cargando = signal(false);
  protected readonly guardando = signal(false);
  protected readonly editando = signal(false);

  protected readonly form = this.fb.nonNullable.group({
    id: this.fb.nonNullable.control<number | null>(null),
    tax_id: '',
    name: '',
    contact_name: '',
    phone: '',
    email: '',
    city: '',
  });

  ngOnInit(): void {
    this.cargar();
  }

  private cargar(): void {
    this.cargando.set(true);
    // Activos e inactivos: desde aquí se vuelve a activar a quien se desactivó.
    this.api.suppliers(false).subscribe({
      next: (pagina) => {
        this.proveedores.set(pagina.results);
        this.cargando.set(false);
      },
      error: (err: unknown) => {
        this.cargando.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  protected nuevo(): void {
    this.form.reset({ id: null, tax_id: '', name: '', contact_name: '', phone: '', email: '', city: '' });
    this.error.set(null);
    this.editando.set(true);
  }

  protected editar(p: Supplier): void {
    this.form.reset({
      id: p.id, tax_id: p.tax_id, name: p.name, contact_name: p.contact_name,
      phone: p.phone, email: p.email, city: p.city,
    });
    this.error.set(null);
    this.editando.set(true);
  }

  protected cancelar(): void {
    this.editando.set(false);
    this.error.set(null);
  }

  protected guardar(evento: Event): void {
    evento.preventDefault();
    const { id, ...datos } = this.form.getRawValue();
    if (!datos.tax_id.trim() || !datos.name.trim()) {
      this.error.set('El documento y el nombre son obligatorios.');
      return;
    }
    this.guardando.set(true);
    this.error.set(null);
    const peticion = id
      ? this.api.updateSupplier(id, datos as SupplierBody)
      : this.api.createSupplier(datos as SupplierBody);
    peticion.subscribe({
      next: () => {
        this.guardando.set(false);
        this.editando.set(false);
        this.cargar();
      },
      error: (err: unknown) => {
        this.guardando.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  protected alternar(p: Supplier): void {
    if (
      p.active &&
      !this.preguntar(
        `¿Desactivar a «${p.name}»?\n\n` +
          'Deja de aparecer al registrar una compra. Las compras que ya tiene se conservan.',
      )
    ) {
      return;
    }
    this.api.updateSupplier(p.id, { active: !p.active }).subscribe({
      next: () => this.cargar(),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }
}
