import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';

import { Employee, EmployeesService } from '../../core/employees/employees.service';
import {
  NOVELTY_KINDS,
  Novelty,
  NoveltiesService,
  NoveltyKind,
} from '../../core/payroll/novelties.service';
import { confirmador } from '../../core/util/confirmar';
import { apiErrorMessage } from '../../core/util/http-error';
import { PageHeader } from '../../shared/page-header/page-header';

@Component({
  selector: 'app-novelties-page',
  imports: [ReactiveFormsModule, DatePipe, PageHeader],
  template: `
    <app-page-header
      title="Novedades"
      subtitle="Incapacidades, licencias, vacaciones y ausencias. Son las que explican por qué un periodo se paga distinto: la nómina las toma al liquidar."
    />

    @if (error(); as mensaje) {
      <p class="alert" role="alert">{{ mensaje }}</p>
    }

    <form class="panel form-row" [formGroup]="form" (submit)="crear($event)">
      <label>
        Trabajador
        <select formControlName="employee">
          <option [value]="''">Elige…</option>
          @for (e of employees(); track e.id) {
            <option [value]="e.id">{{ e.full_name }}</option>
          }
        </select>
      </label>
      <label>
        Tipo
        <select formControlName="kind" (change)="sugerirPorcentaje()">
          @for (k of kinds; track k.value) {
            <option [value]="k.value">{{ k.label }}</option>
          }
        </select>
      </label>
      <label>
        Desde
        <input type="date" formControlName="start_date" />
      </label>
      <label>
        Hasta
        <input type="date" formControlName="end_date" />
      </label>
      <label>
        Se paga
        <input type="number" step="0.01" min="0" max="100" formControlName="percentage" />
        <small class="muted">% del salario del día</small>
      </label>
      <label class="grow">
        Observaciones
        <input type="text" maxlength="200" formControlName="notes" />
      </label>
      <button class="btn btn--primary" type="submit" [disabled]="guardando()">Registrar</button>
    </form>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Trabajador</th><th>Tipo</th><th>Desde</th><th>Hasta</th>
            <th class="num">Días</th><th class="num">Se paga</th><th>Observaciones</th><th></th>
          </tr>
        </thead>
        <tbody>
          @for (n of novelties(); track n.id) {
            <tr>
              <td>{{ n.employee_name }}</td>
              <td>{{ n.kind_display }}</td>
              <td>{{ n.start_date | date: 'dd/MM/yyyy' }}</td>
              <td>{{ n.end_date | date: 'dd/MM/yyyy' }}</td>
              <td class="num">{{ n.days }}</td>
              <td class="num">{{ porcentaje(n.percentage) }} %</td>
              <td>{{ n.notes || '—' }}</td>
              <td>
                <button class="btn btn--ghost btn--sm" type="button" (click)="borrar(n)">
                  Quitar
                </button>
              </td>
            </tr>
          } @empty {
            <tr><td colspan="8" class="empty">No hay novedades registradas.</td></tr>
          }
        </tbody>
      </table>
    </div>
  `,
  styles: `
    .form-row {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      gap: 12px;
      margin-bottom: 16px;
    }
    .form-row label {
      display: flex;
      flex-direction: column;
      gap: 4px;
      font-size: 13px;
    }
    .grow {
      flex: 1 1 220px;
    }
  `,
})
export class NoveltiesPage implements OnInit {
  private readonly fb = inject(FormBuilder);
  /** `confirm`, en el idioma de la pantalla. */
  private readonly preguntar = confirmador();
  private readonly api = inject(NoveltiesService);
  private readonly employeesApi = inject(EmployeesService);

  protected readonly kinds = NOVELTY_KINDS;
  protected readonly novelties = signal<Novelty[]>([]);
  protected readonly employees = signal<Employee[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly guardando = signal(false);

  protected readonly form = this.fb.nonNullable.group({
    employee: this.fb.nonNullable.control<number | ''>(''),
    kind: 'incapacidad_general' as NoveltyKind,
    start_date: '',
    end_date: '',
    percentage: this.fb.nonNullable.control<string | number>('66.67'),
    notes: '',
  });

  ngOnInit(): void {
    this.cargar();
    this.employeesApi.list({ active: 'true', pageSize: 200 }).subscribe({
      next: (pagina) => this.employees.set(pagina.results),
      error: () => undefined,
    });
  }

  private cargar(): void {
    this.api.list().subscribe({
      next: (pagina) => this.novelties.set(pagina.results),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  /** Al cambiar de tipo se propone lo que paga la ley, sin impedir cambiarlo. */
  protected sugerirPorcentaje(): void {
    const tipo = this.kinds.find((k) => k.value === this.form.controls.kind.value);
    if (tipo) this.form.controls.percentage.setValue(tipo.percentage);
  }

  protected crear(evento: Event): void {
    evento.preventDefault();
    const v = this.form.getRawValue();
    if (!v.employee || !v.start_date || !v.end_date) {
      this.error.set('Indica el trabajador y las dos fechas.');
      return;
    }
    this.guardando.set(true);
    this.error.set(null);
    this.api
      .create({
        employee: Number(v.employee),
        kind: v.kind,
        start_date: v.start_date,
        end_date: v.end_date,
        percentage: String(v.percentage),
        notes: v.notes.trim(),
      })
      .subscribe({
        next: () => {
          this.guardando.set(false);
          this.form.patchValue({ start_date: '', end_date: '', notes: '' });
          this.cargar();
        },
        error: (err: unknown) => {
          this.guardando.set(false);
          this.error.set(apiErrorMessage(err));
        },
      });
  }

  /** «66.67» → «66,67»: sin ceros de relleno y con el separador de aquí. */
  protected porcentaje(valor: string): string {
    return Number(valor).toLocaleString(undefined, { maximumFractionDigits: 2 });
  }

  /** Una fecha ISO como se lee: 05/12/2026. */
  protected fecha(iso: string): string {
    return new Date(`${iso}T00:00:00`).toLocaleDateString();
  }

  protected borrar(novedad: Novelty): void {
    const seguro = this.preguntar(
      `¿Quitar la novedad de ${novedad.employee_name}?\n\n` +
        `${novedad.kind_display}, del ${this.fecha(novedad.start_date)} al ` +
        `${this.fecha(novedad.end_date)}.\n\n` +
        'Si ya hay una nómina cerrada que la incluye, esa nómina no cambia: ' +
        'hay que reabrirla y recalcularla.',
    );
    if (!seguro) return;
    this.api.remove(novedad.id).subscribe({
      next: () => this.cargar(),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }
}
