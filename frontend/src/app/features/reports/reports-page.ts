import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { Observable } from 'rxjs';

import { AuthService } from '../../core/auth/auth.service';
import { I18n } from '../../core/i18n/i18n.service';
import { nombreArchivo } from '../../core/util/nombre-archivo';
import { Employee, EmployeesService } from '../../core/employees/employees.service';
import { PayrollPeriod, PayrollService } from '../../core/payroll/payroll.service';
import { ProjectSummary, ProjectsService } from '../../core/projects/projects.service';
import { ReportFormat, ReportsService } from '../../core/reports/reports.service';
import { saveBlob } from '../../core/util/download';
import { apiErrorMessage } from '../../core/util/http-error';
import { CompanyService } from '../../core/tenant/company.service';
import { PageHeader } from '../../shared/page-header/page-header';

@Component({
  selector: 'app-reports-page',
  imports: [ReactiveFormsModule, PageHeader],
  templateUrl: './reports-page.html',
  styleUrl: './reports-page.scss',
})
export class ReportsPage implements OnInit {
  protected readonly companies = inject(CompanyService);
  private readonly fb = inject(FormBuilder);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18n);
  private readonly reports = inject(ReportsService);
  private readonly payrollApi = inject(PayrollService);
  private readonly projectsApi = inject(ProjectsService);
  private readonly employeesApi = inject(EmployeesService);

  protected readonly canPayroll = computed(() => this.companies.hasAnyRole(['Administrador', 'RRHH']));
  protected readonly canFinance = computed(() => this.companies.hasAnyRole(['Administrador']));
  /**
   * Las prestaciones sociales son colombianas.
   *
   * Prima, cesantías e intereses no existen en Estados Unidos: el reporte
   * salía igual, siempre vacío, y su explicación hablaba de «la prima» y «el
   * semestre» a una empresa de Florida. No era un texto sin traducir: era un
   * reporte que allí no significa nada.
   */
  protected readonly esColombia = computed(() => this.companies.current()?.country === 'CO');

  protected readonly projects = signal<ProjectSummary[]>([]);
  protected readonly periods = signal<PayrollPeriod[]>([]);
  protected readonly employees = signal<Employee[]>([]);
  /** Clave del reporte en curso (ej. 'attendance-xlsx'), para bloquear sus botones. */
  protected readonly busy = signal<string | null>(null);
  protected readonly errors = signal<Record<string, string>>({});

  protected readonly attendance = this.fb.group({
    date_from: this.fb.nonNullable.control(''),
    date_to: this.fb.nonNullable.control(''),
    project: this.fb.control<number | null>(null),
  });
  protected readonly payroll = this.fb.group({ period: this.fb.control<number | null>(null) });
  protected readonly benefits = this.fb.group({
    date_from: this.fb.nonNullable.control(''),
    date_to: this.fb.nonNullable.control(''),
    employee: this.fb.control<number | null>(null),
  });
  protected readonly certificate = this.fb.group({
    employee: this.fb.control<number | null>(null),
    salary: this.fb.nonNullable.control(false),
  });
  protected readonly finance = this.fb.group({
    project: this.fb.control<number | null>(null),
    date_from: this.fb.nonNullable.control(''),
    date_to: this.fb.nonNullable.control(''),
  });

  ngOnInit(): void {
    this.projectsApi.list().subscribe((p) => this.projects.set(p.results));
    if (this.canPayroll()) {
      this.payrollApi.list().subscribe((p) => this.periods.set(p.results));
      this.employeesApi
        .list({ active: 'true', pageSize: 200 })
        .subscribe({ next: (p) => this.employees.set(p.results), error: () => undefined });
    }
  }

  /**
   * «1/12/2026 – 15/12/2026 (Todos, abierto)», ya en el idioma activo.
   *
   * Se arma aquí y no en la plantilla porque dentro de un `<option>` no se
   * pueden separar los trozos, y el traductor compara textos enteros.
   */
  protected etiquetaPeriodo(p: PayrollPeriod): string {
    const t = (texto: string) => this.i18n.t(texto);
    const fecha = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString();
    const obra = p.project_name ?? t('Todos');
    const estado = t(p.status === 'OPEN' ? 'abierto' : 'cerrado');
    return `${fecha(p.start_date)} – ${fecha(p.end_date)} (${obra}, ${estado})`;
  }

  protected downloadAttendance(fmt: ReportFormat): void {
    const { date_from, date_to, project } = this.attendance.getRawValue();
    if (!date_from || !date_to) return this.fail('attendance', 'Indica la fecha inicial y la final.');
    this.run('attendance', fmt, this.reports.attendance(fmt, { date_from, date_to, project }), `asistencia_${date_from}_${date_to}`);
  }

  protected downloadPayroll(fmt: ReportFormat): void {
    const id = this.payroll.getRawValue().period;
    if (!id) return this.fail('payroll', 'Elige un periodo.');
    this.run('payroll', fmt, this.reports.payroll(id, fmt), `nomina_${id}`);
  }

  protected downloadBenefits(fmt: ReportFormat): void {
    const { date_from, date_to, employee } = this.benefits.getRawValue();
    if (!date_from || !date_to) return this.fail('benefits', 'Indica la fecha inicial y la final.');
    this.run(
      'benefits', fmt,
      this.reports.benefits(fmt, { date_from, date_to, employee }),
      `prestaciones_${date_from}_${date_to}`,
    );
  }

  protected downloadCertificate(): void {
    const { employee, salary } = this.certificate.getRawValue();
    if (!employee) return this.fail('certificate', 'Elige un trabajador.');
    this.run(
      'certificate', 'pdf',
      this.reports.employmentCertificate(employee, salary),
      `certificacion_${employee}`,
    );
  }

  protected downloadFinance(fmt: ReportFormat): void {
    const { project, date_from, date_to } = this.finance.getRawValue();
    if (!project) return this.fail('finance', 'Elige un proyecto.');
    this.run('finance', fmt, this.reports.finance(project, fmt, date_from, date_to), `finanzas_${project}`);
  }

  protected downloadLedger(fmt: ReportFormat): void {
    const { project, date_from, date_to } = this.finance.getRawValue();
    this.run('ledger', fmt, this.reports.financeLedger(fmt, { project, date_from, date_to }), project ? `registro_${project}` : 'finanzas_global');
  }

  protected isBusy(section: string): boolean {
    return this.busy()?.startsWith(section) ?? false;
  }

  private fail(section: string, message: string): void {
    this.errors.update((e) => ({ ...e, [section]: message }));
  }

  private run(section: string, fmt: ReportFormat, request: Observable<Blob>, baseName: string): void {
    if (this.busy()) return;
    this.busy.set(`${section}-${fmt}`);
    this.errors.update((e) => ({ ...e, [section]: '' }));
    request.subscribe({
      next: (blob) => {
        this.busy.set(null);
        // El nombre del archivo también es pantalla: quien lo guarda lo ve
        // en su carpeta de descargas, no dentro del documento.
        saveBlob(blob, `${nombreArchivo(baseName, this.i18n.lang() === 'en')}.${fmt}`);
      },
      error: (err: unknown) => {
        this.busy.set(null);
        this.fail(section, apiErrorMessage(err, 'No se pudo generar el reporte.'));
      },
    });
  }
}
