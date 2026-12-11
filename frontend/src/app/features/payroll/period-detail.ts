import { DatePipe } from '@angular/common';
import { Component, OnInit, computed, inject, input, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { Observable } from 'rxjs';

import { AuthService } from '../../core/auth/auth.service';
import {
  CONCEPT_KIND_NAMES,
  LineConcept,
  PayrollLine,
  PayrollPeriodDetail,
  PayrollRegime,
  PayrollService,
  REGIME_NAMES,
} from '../../core/payroll/payroll.service';
import { ReportFormat, ReportsService } from '../../core/reports/reports.service';
import { I18n } from '../../core/i18n/i18n.service';
import { nombreArchivo } from '../../core/util/nombre-archivo';
import { apiErrorMessage } from '../../core/util/http-error';
import { saveBlob } from '../../core/util/download';
import { formatMoney } from '../../core/util/money';
import { CompanyService } from '../../core/tenant/company.service';
import { PageHeader } from '../../shared/page-header/page-header';

@Component({
  selector: 'app-period-detail',
  imports: [ReactiveFormsModule, DatePipe, PageHeader],
  templateUrl: './period-detail.html',
})
export class PeriodDetail implements OnInit {
  protected readonly companies = inject(CompanyService);
  private readonly api = inject(PayrollService);
  private readonly i18n = inject(I18n);
  private readonly reports = inject(ReportsService);
  private readonly auth = inject(AuthService);
  private readonly fb = inject(FormBuilder);

  /** Viene de la ruta /nomina/:id (withComponentInputBinding). */
  readonly id = input.required<string>();

  protected readonly money = formatMoney;
  protected readonly period = signal<PayrollPeriodDetail | null>(null);
  protected readonly loading = signal(true);
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly confirmingClose = signal(false);
  protected readonly confirmingReopen = signal(false);
  protected readonly adjusting = signal<PayrollLine | null>(null);
  /** La línea cuyo desprendible se está generando, para no pedirlo dos veces. */
  protected readonly printing = signal<number | null>(null);
  /** Qué descarga del periodo está en curso: 'nomina' o 'zip'. */
  protected readonly downloading = signal<string | null>(null);
  /** Líneas con el detalle del cálculo desplegado. */
  private readonly expanded = signal<ReadonlySet<number>>(new Set());

  /**
   * ¿El pago sale de horas? En la nómina mensual y en las prestaciones no, y
   * entonces «Horas» y «Tarifa/h» solo enseñan ceros.
   */
  /**
   * «1 dic. — 15 dic. 2026», con los meses del idioma de la pantalla.
   *
   * Antes tomaba el idioma del navegador, no el de la aplicación: en un Chrome
   * en español, la cabecera de una empresa de Estados Unidos decía «7 dic —
   * 13 dic 2026» con la pantalla entera en inglés. El mes abreviado es de las
   * pocas fechas donde el idioma se ve.
   */
  protected rango(desde: string, hasta: string): string {
    const locale = this.i18n.lang() === 'en' ? 'en-US' : 'es-CO';
    const dia = (iso: string, conAnio = false) =>
      new Date(`${iso}T00:00:00`).toLocaleDateString(locale, {
        day: 'numeric',
        month: 'short',
        ...(conAnio ? { year: 'numeric' } : {}),
      });
    return `${dia(desde)} — ${dia(hasta, true)}`;
  }

  protected readonly regimeName = (code: string) =>
    REGIME_NAMES[code as PayrollRegime] ?? code;

  protected readonly porHoras = computed(() => {
    const regime = this.period()?.regime;
    return regime === 'informal' || regime === 'us_hourly';
  });

  protected readonly isOpen = computed(() => this.period()?.status === 'OPEN');
  /** Solo el Administrador (o SuperAdmin) cierra: es irreversible. */
  protected readonly canClose = computed(() => this.companies.hasAnyRole(['Administrador']));
  protected readonly totals = computed(() => Object.entries(this.period()?.totals ?? {}));

  protected isExpanded(lineId: number): boolean {
    return this.expanded().has(lineId);
  }

  protected toggleDetail(lineId: number): void {
    const siguiente = new Set(this.expanded());
    if (!siguiente.delete(lineId)) siguiente.add(lineId);
    this.expanded.set(siguiente);
  }

  /**
   * Las partidas agrupadas por tipo, en el orden del desprendible: primero lo
   * que se devenga, luego lo que se descuenta, después lo que paga la empresa
   * por encima y al final lo que se provisiona.
   */
  protected grupos(linea: PayrollLine): {
    kind: LineConcept['kind'];
    label: string;
    total: string;
    items: LineConcept[];
  }[] {
    const orden: LineConcept['kind'][] = ['earning', 'deduction', 'employer', 'provision'];
    return orden
      .map((kind) => {
        const items = linea.concepts.filter((c) => c.kind === kind);
        const total = items.reduce((suma, c) => suma + Number(c.amount), 0);
        return { kind, label: CONCEPT_KIND_NAMES[kind], total: String(total), items };
      })
      .filter((grupo) => grupo.items.length > 0);
  }

  /** Horas y días sin ceros de relleno: «40» y no «40.0000». */
  protected quantity(value: string): string {
    const numero = Number(value);
    return Number.isFinite(numero) ? String(Number(numero.toFixed(2))) : value;
  }

  // Un <input type="number"> entrega number al editarlo y string al precargarlo.
  protected readonly adjustForm = this.fb.nonNullable.group({
    amount: this.fb.nonNullable.control<string | number>(''),
    reason: '',
  });

  ngOnInit(): void {
    this.api.detail(Number(this.id())).subscribe({
      next: (p) => {
        this.period.set(p);
        this.loading.set(false);
      },
      error: (err: unknown) => {
        this.loading.set(false);
        this.error.set(apiErrorMessage(err, 'No se pudo cargar el periodo.'));
      },
    });
  }

  protected recalculate(): void {
    this.run(this.api.recalculate(Number(this.id())));
  }

  /** Quién tiene el contrato por debajo del mínimo legal del país. */
  protected readonly bajoMinimo = computed(() =>
    (this.period()?.lines ?? [])
      .filter((l: PayrollLine) => l.below_minimum)
      .map((l: PayrollLine) => l.employee.full_name),
  );
  protected readonly aceptaMinimo = signal(false);

  protected alternarMinimo(): void {
    this.aceptaMinimo.update((v) => !v);
  }

  protected askClose(): void {
    this.aceptaMinimo.set(false);
    this.confirmingClose.set(true);
  }

  protected cancelClose(): void {
    this.confirmingClose.set(false);
  }

  protected confirmClose(): void {
    this.confirmingClose.set(false);
    this.run(this.api.close(Number(this.id()), this.aceptaMinimo()));
  }

  protected askReopen(): void {
    this.confirmingReopen.set(true);
  }

  protected cancelReopen(): void {
    this.confirmingReopen.set(false);
  }

  protected confirmReopen(): void {
    this.confirmingReopen.set(false);
    this.run(this.api.reopen(Number(this.id())));
  }

  /**
   * El desprendible de un trabajador, en PDF.
   *
   * No se bloquea la pantalla entera mientras se genera: en una quincena se
   * bajan treinta seguidos y `busy()` haría esperar a cada uno por el anterior.
   */
  protected downloadPayslip(line: PayrollLine): void {
    if (this.printing()) return;
    this.printing.set(line.id);
    this.error.set(null);
    this.reports.payslip(line.id).subscribe({
      next: (blob) => {
        this.printing.set(null);
        saveBlob(blob, `${this.archivo(`desprendible_${line.employee.full_name}`)}.pdf`);
      },
      error: (err: unknown) => {
        this.printing.set(null);
        this.error.set(apiErrorMessage(err, 'No se pudo generar el desprendible.'));
      },
    });
  }

  /**
   * La nómina del periodo: el listado y lo que se paga, que es lo que casi
   * siempre hace falta. Los desprendibles uno a uno son la otra cosa.
   */
  protected downloadPayroll(fmt: ReportFormat): void {
    const id = Number(this.id());
    this.descargar('nomina', this.reports.payroll(id, fmt), `nomina_${id}.${fmt}`);
  }

  /** Los desprendibles de todos, cada uno en su PDF, dentro de un ZIP. */
  protected downloadBundle(): void {
    const p = this.period();
    if (!p) return;
    this.descargar(
      'zip',
      this.reports.payslipBundle(Number(this.id())),
      `desprendibles_${p.start_date}_${p.end_date}.zip`,
    );
  }

  /** El nombre de la descarga, en el idioma de la pantalla. */
  private archivo(base: string): string {
    return nombreArchivo(base, this.i18n.lang() === 'en');
  }

  private descargar(que: string, request: Observable<Blob>, archivo: string): void {
    if (this.downloading()) return;
    this.downloading.set(que);
    this.error.set(null);
    request.subscribe({
      next: (blob) => {
        this.downloading.set(null);
        const punto = archivo.lastIndexOf('.');
        saveBlob(blob, this.archivo(archivo.slice(0, punto)) + archivo.slice(punto));
      },
      error: (err: unknown) => {
        this.downloading.set(null);
        this.error.set(apiErrorMessage(err, 'No se pudo generar la descarga.'));
      },
    });
  }

  protected openAdjust(line: PayrollLine): void {
    this.adjusting.set(line);
    this.adjustForm.reset({ amount: line.adjustment, reason: line.notes });
    this.error.set(null);
  }

  protected closeAdjust(): void {
    this.adjusting.set(null);
  }

  protected saveAdjust(): void {
    const line = this.adjusting();
    if (!line || this.busy()) return;
    const { amount: rawAmount, reason } = this.adjustForm.getRawValue();
    const amount = String(rawAmount ?? '').trim();
    if (amount === '' || Number.isNaN(Number(amount))) {
      this.error.set('Ingresa un monto válido (positivo o negativo).');
      return;
    }
    if (Number(amount) !== 0 && !reason.trim()) {
      this.error.set('Todo ajuste requiere un motivo.');
      return;
    }
    this.busy.set(true);
    this.error.set(null);
    this.api.adjust(line.id, amount, reason.trim()).subscribe({
      next: () => {
        this.adjusting.set(null);
        this.reload();
      },
      error: (err: unknown) => {
        this.busy.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  private run(request: ReturnType<PayrollService['recalculate']>): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    request.subscribe({
      next: (p) => {
        this.busy.set(false);
        this.period.set(p);
      },
      error: (err: unknown) => {
        this.busy.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  private reload(): void {
    this.api.detail(Number(this.id())).subscribe({
      next: (p) => {
        this.busy.set(false);
        this.period.set(p);
      },
      error: (err: unknown) => {
        this.busy.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }
}
