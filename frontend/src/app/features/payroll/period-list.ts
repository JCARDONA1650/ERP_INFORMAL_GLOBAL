import { DatePipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';

import { BillingService } from '../../core/billing/billing.service';
import { Page } from '../../core/models/page';
import {
  BENEFIT_REGIMES,
  PayrollPeriod,
  PayrollRegime,
  PayrollService,
  PeriodStatus,
  REGIME_NAMES,
  suggestedRange,
} from '../../core/payroll/payroll.service';
import { ProjectSummary, ProjectsService } from '../../core/projects/projects.service';
import { apiErrorMessage } from '../../core/util/http-error';
import { CompanyService } from '../../core/tenant/company.service';
import { PageHeader } from '../../shared/page-header/page-header';

const PAGE_SIZE = 25;

@Component({
  selector: 'app-period-list',
  imports: [ReactiveFormsModule, RouterLink, DatePipe, PageHeader],
  templateUrl: './period-list.html',
})
export class PeriodList implements OnInit {
  protected readonly companies = inject(CompanyService);
  private readonly fb = inject(FormBuilder);
  private readonly api = inject(PayrollService);
  private readonly projectsApi = inject(ProjectsService);
  private readonly billing = inject(BillingService);
  private readonly router = inject(Router);

  protected readonly data = signal<Page<PayrollPeriod> | null>(null);
  protected readonly projects = signal<ProjectSummary[]>([]);
  protected readonly page = signal(1);
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly createError = signal<string | null>(null);
  protected readonly creating = signal(false);
  protected readonly totalPages = computed(() =>
    Math.max(1, Math.ceil((this.data()?.count ?? 0) / PAGE_SIZE)),
  );

  /** Modos que incluye el plan contratado. Sin plan, solo el informal. */
  protected readonly regimes = signal<PayrollRegime[]>(['informal']);
  protected readonly regimeName = (code: PayrollRegime | string) =>
    REGIME_NAMES[code as PayrollRegime] ?? code;

  protected readonly filter = this.fb.nonNullable.control<PeriodStatus | ''>('');
  protected readonly month = this.fb.nonNullable.control('');
  protected readonly form = this.fb.group({
    start_date: this.fb.nonNullable.control(''),
    end_date: this.fb.nonNullable.control(''),
    project: this.fb.control<number | null>(null),
    regime: this.fb.nonNullable.control<PayrollRegime>('informal'),
    posts_expense: this.fb.nonNullable.control(false),
  });

  /** ¿Lo que se está creando liquida una prestación y no el mes trabajado? */
  protected readonly esPrestacion = signal(false);

  ngOnInit(): void {
    this.projectsApi.list().subscribe((p) => this.projects.set(p.results));
    this.billing.status().subscribe({
      next: (estado) => {
        const incluidos = (estado.plan?.regimes ?? ['informal']) as PayrollRegime[];
        this.regimes.set(incluidos);
        if (!incluidos.includes(this.form.controls.regime.value)) {
          this.form.controls.regime.setValue(incluidos[0]);
        }
      },
      // Sin respuesta del plan se deja el informal, que vale siempre.
      error: () => undefined,
    });
    this.load();
  }

  /**
   * Al cambiar de modo se propone el rango habitual de esa liquidación: el
   * semestre de la prima, el año de las cesantías. Las fechas siguen siendo
   * editables; esto solo evita teclear lo de siempre y equivocarse.
   */
  protected regimeChanged(): void {
    const regime = this.form.controls.regime.value;
    this.esPrestacion.set(BENEFIT_REGIMES.includes(regime));
    const rango = suggestedRange(regime);
    if (rango) {
      this.form.patchValue({ start_date: rango[0], end_date: rango[1] });
    }
  }

  protected applyFilter(): void {
    this.page.set(1);
    this.load();
  }

  protected goTo(page: number): void {
    this.page.set(page);
    this.load();
  }

  protected create(): void {
    const { start_date, end_date, project, regime, posts_expense } = this.form.getRawValue();
    if (!start_date || !end_date) {
      this.createError.set('Indica la fecha inicial y la final.');
      return;
    }
    this.creating.set(true);
    this.createError.set(null);
    // Solo se manda cuando se pide lo contrario de lo normal: así el servidor
    // sigue decidiendo por el régimen mientras nadie diga otra cosa.
    const forzarGasto = this.esPrestacion() && posts_expense ? true : null;
    this.api.create({ start_date, end_date, project, regime, posts_expense: forzarGasto }).subscribe({
      next: (period) => {
        this.creating.set(false);
        void this.router.navigate(this.companies.link('nomina', period.id));
      },
      error: (err: unknown) => {
        this.creating.set(false);
        this.createError.set(apiErrorMessage(err));
      },
    });
  }

  private load(): void {
    this.loading.set(true);
    this.error.set(null);
    this.api.list(this.filter.value, this.page(), this.month.value).subscribe({
      next: (res) => {
        this.data.set(res);
        this.loading.set(false);
      },
      error: (err: unknown) => {
        this.loading.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }
}
