import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';

import {
  ArlClass,
  ContractType,
  Employee,
  EmployeeBody,
  EmployeesService,
  PayType,
  RateEntry,
} from '../../core/employees/employees.service';
import { LegalService } from '../../core/legal/legal.service';
import { readPath } from '../../core/legal/legal.models';
import { CompanyService } from '../../core/tenant/company.service';
import { Page } from '../../core/models/page';
import { confirmador } from '../../core/util/confirmar';
import { apiErrorMessage } from '../../core/util/http-error';
import { formatMoney } from '../../core/util/money';
import { PageHeader } from '../../shared/page-header/page-header';

const PAGE_SIZE = 25;

/**
 * Piso legal del salario integral, en salarios mínimos: 10 más el 30 % de
 * factor prestacional (CST art. 132). Es el respaldo si el parámetro legal no
 * está cargado; el valor que manda es el de «Parámetros legales».
 */
const INTEGRAL_EN_SMMLV = 13;

interface SimilarEmployee {
  id: number;
  full_name: string;
  document_id: string | null;
}

@Component({
  selector: 'app-employees-page',
  imports: [ReactiveFormsModule, DatePipe, PageHeader],
  templateUrl: './employees-page.html',
})
export class EmployeesPage implements OnInit {
  private readonly fb = inject(FormBuilder);
  /** `confirm`, en el idioma de la pantalla. */
  private readonly preguntar = confirmador();
  private readonly api = inject(EmployeesService);
  private readonly companies = inject(CompanyService);
  private readonly legal = inject(LegalService);

  protected readonly money = formatMoney;
  protected readonly data = signal<Page<Employee> | null>(null);
  protected readonly page = signal(1);
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly totalPages = computed(() =>
    Math.max(1, Math.ceil((this.data()?.count ?? 0) / PAGE_SIZE)),
  );

  // Crear / editar
  protected readonly formOpen = signal(false);
  protected readonly editing = signal<Employee | null>(null);
  protected readonly saving = signal(false);
  protected readonly formError = signal<string | null>(null);
  protected readonly similar = signal<SimilarEmployee[]>([]);

  // Tarifas
  protected readonly ratesFor = signal<Employee | null>(null);
  protected readonly rates = signal<RateEntry[]>([]);
  protected readonly rateError = signal<string | null>(null);

  protected readonly filters = this.fb.nonNullable.group({
    search: '',
    active: '' as 'true' | 'false' | '',
  });

  protected readonly form = this.fb.nonNullable.group({
    full_name: '',
    document_id: '',
    position: '',
    pay_type: 'hourly' as PayType,
    daily_rate: this.fb.nonNullable.control<string | number>(''),
    currency: 'USD',
    initial_rate: this.fb.nonNullable.control<string | number>(''),
    // Nómina formal: solo se piden en empresas colombianas.
    monthly_salary: this.fb.nonNullable.control<string | number>(''),
    contract_type: '' as ContractType | '',
    integral_salary: false,
    arl_risk_class: '' as ArlClass | '',
    eps: '',
    afp: '',
    ccf: '',
    hire_date: '',
    termination_date: '',
  });

  /** La nómina formal solo existe en Colombia: en EE. UU. estos campos estorban. */
  protected readonly esColombia = computed(() => this.companies.current()?.country === 'CO');

  /**
   * El salario mínimo vigente, para avisar cuando el contrato queda por debajo.
   *
   * No se bloquea: hay contratos de tiempo parcial y aprendices que cobran
   * menos y son legales. Pero tampoco se guarda en silencio, como pasaba antes:
   * el error aparecía quince días después, al intentar cerrar la nómina.
   */
  protected readonly smmlv = signal<number | null>(null);
  /**
   * Cuántos salarios mínimos vale el piso del salario integral: 13 por ley
   * (10 más el 30 % de factor prestacional, CST art. 132). Se lee de los
   * parámetros legales, como todo lo demás, con la cifra de la norma de
   * respaldo si no está cargada.
   */
  protected readonly integralEnSmmlv = signal(INTEGRAL_EN_SMMLV);
  /**
   * ¿El tope sigue siendo el de la ley? Si alguien lo cambió en «Parámetros
   * legales», citar «10 más el 30 % del artículo 132» al lado de otra cifra es
   * citar una norma que ya no es la que se está aplicando.
   */
  protected readonly topeEsElDeLaLey = computed(
    () => this.integralEnSmmlv() === INTEGRAL_EN_SMMLV,
  );
  /** Lo tecleado en el formulario. Un `computed` no ve los cambios de un
   * control reactivo: sin esta copia, el aviso se quedaba colgado al cambiar
   * el tipo de contrato sin tocar el salario. */
  private readonly loTecleado = signal<Partial<ReturnType<EmployeesPage['snapshot']>>>({});
  /**
   * Contra qué mínimo se mide este contrato.
   *
   * El integral tiene el suyo, y es otro: 13 SMMLV. Darlo por bueno porque «el
   * integral va muy por encima del mínimo» confunde la regla con la garantía.
   * Un integral de 1.500.000 no es un salario alto: es un contrato inválido, y
   * como tal se liquida sin prima ni cesantías. Paga de menos y, hasta ahora,
   * la ficha lo guardaba sin decir nada.
   *
   * El aprendiz sigue fuera: tiene su propia tabla.
   */
  protected readonly minimoAplicable = computed(() => {
    const minimo = this.smmlv();
    const v = this.loTecleado();
    if (!minimo || v.contract_type === 'aprendiz') return null;
    return v.integral_salary ? minimo * this.integralEnSmmlv() : minimo;
  });

  protected readonly esIntegral = computed(() => !!this.loTecleado().integral_salary);

  protected readonly salarioBajo = computed(() => {
    const minimo = this.minimoAplicable();
    const salario = Number(this.loTecleado().monthly_salary);
    if (!minimo || !salario || Number.isNaN(salario)) return false;
    return salario < minimo;
  });

  /**
   * Cómo se le paga, en la lista.
   *
   * Hay tres formas de pago y la tabla solo conocía dos: quien cobra salario
   * mensual salía como «Por día · COP 0 / día», que es una cifra falsa sobre
   * la nómina de alguien. No afectaba al cálculo, pero quien abre esta
   * pantalla no está leyendo el cálculo: está leyendo esto.
   */
  protected comoSePaga(e: Employee): string {
    if (e.pay_type === 'hourly') return 'Por hora';
    if (e.pay_type === 'monthly') return 'Mensual';
    return 'Por día';
  }

  /** Lo que gana, con su unidad. Al Supervisor no le llega ninguna: dice «—». */
  protected cuantoGana(e: Employee): string {
    if (e.pay_type === 'hourly') {
      return e.hourly_rate == null ? '—' : this.money(e.hourly_rate, e.currency);
    }
    if (e.pay_type === 'monthly') {
      return e.monthly_salary == null
        ? '—'
        : `${this.money(e.monthly_salary, e.currency)} / mes`;
    }
    return e.daily_rate == null ? '—' : `${this.money(e.daily_rate, e.currency)} / día`;
  }

  private snapshot() {
    return this.form.getRawValue();
  }

  protected readonly rateForm = this.fb.nonNullable.group({
    rate: this.fb.nonNullable.control<string | number>(''),
    effective_from: '',
  });

  ngOnInit(): void {
    this.load();
    this.form.valueChanges.subscribe(() => this.loTecleado.set(this.snapshot()));
    if (this.esColombia()) {
      const hoy = new Date().toISOString().slice(0, 10);
      this.legal.load(hoy).subscribe({
        next: (p) => {
          const valor = Number(readPath(p.values, 'smmlv'));
          this.smmlv.set(valor > 0 ? valor : null);
          const integral = Number(readPath(p.values, 'topes.salario_integral_smmlv'));
          if (integral > 0) this.integralEnSmmlv.set(integral);
        },
        // Sin el valor legal simplemente no se avisa: la ficha sigue funcionando.
        error: () => this.smmlv.set(null),
      });
    }
  }

  protected search(): void {
    this.page.set(1);
    this.load();
  }

  protected goTo(page: number): void {
    this.page.set(page);
    this.load();
  }

  // ───────── crear / editar ─────────
  protected openNew(): void {
    this.editing.set(null);
    this.ratesFor.set(null);
    this.similar.set([]);
    this.formError.set(null);
    this.form.reset({
      full_name: '', document_id: '', position: '', pay_type: 'hourly',
      daily_rate: '', currency: 'USD', initial_rate: '',
      monthly_salary: '', contract_type: '', integral_salary: false,
      arl_risk_class: '', eps: '', afp: '', ccf: '', hire_date: '', termination_date: '',
    });
    this.formOpen.set(true);
  }

  protected edit(e: Employee): void {
    this.editing.set(e);
    this.ratesFor.set(null);
    this.similar.set([]);
    this.formError.set(null);
    this.form.reset({
      full_name: e.full_name,
      document_id: e.document_id ?? '',
      position: e.position,
      pay_type: e.pay_type,
      daily_rate: e.daily_rate,
      currency: e.currency,
      initial_rate: '',
      monthly_salary: e.monthly_salary ?? '',
      contract_type: e.contract_type ?? '',
      integral_salary: e.integral_salary ?? false,
      arl_risk_class: e.arl_risk_class ?? '',
      eps: e.eps ?? '',
      afp: e.afp ?? '',
      ccf: e.ccf ?? '',
      hire_date: e.hire_date ?? '',
      termination_date: e.termination_date ?? '',
    });
    this.formOpen.set(true);
  }

  protected closeForm(): void {
    this.formOpen.set(false);
    this.editing.set(null);
    this.similar.set([]);
  }

  protected save(confirmDuplicate = false): void {
    if (this.saving()) return;
    const v = this.form.getRawValue();
    if (!v.full_name.trim()) return this.formError.set('Ingresa el nombre completo.');

    const body: EmployeeBody = {
      full_name: v.full_name.trim(),
      document_id: v.document_id.trim() || null,
      position: v.position.trim(),
      pay_type: v.pay_type,
      currency: v.currency,
    };
    if (v.pay_type === 'daily' && String(v.daily_rate).trim() !== '') body.daily_rate = String(v.daily_rate);
    const editing = this.editing();
    if (!editing && v.pay_type === 'hourly' && String(v.initial_rate).trim() !== '') {
      body.initial_rate = String(v.initial_rate);
    }
    if (this.esColombia()) {
      body.contract_type = v.contract_type;
      body.integral_salary = v.integral_salary;
      body.arl_risk_class = v.arl_risk_class;
      body.eps = v.eps.trim();
      body.afp = v.afp.trim();
      body.ccf = v.ccf.trim();
      // Las fechas vacías van como nulas: el servidor no acepta cadena vacía.
      body.hire_date = v.hire_date || null;
      body.termination_date = v.termination_date || null;
      if (String(v.monthly_salary).trim() !== '') {
        body.monthly_salary = String(v.monthly_salary);
      }
    }
    if (confirmDuplicate) body.confirm_duplicate = true;

    this.saving.set(true);
    this.formError.set(null);
    const request = editing ? this.api.update(editing.id, body) : this.api.create(body);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.closeForm();
        this.load();
      },
      error: (err: unknown) => {
        this.saving.set(false);
        if (err instanceof HttpErrorResponse && err.status === 409 && Array.isArray(err.error?.similar)) {
          this.similar.set(err.error.similar); // posible homónimo: pide confirmar
          return;
        }
        this.formError.set(apiErrorMessage(err));
      },
    });
  }

  protected confirmDuplicate(): void {
    this.save(true);
  }

  // ───────── activar / desactivar ─────────
  protected toggleActive(e: Employee): void {
    // Desactivar a un trabajador lo saca de la marcación y de los periodos
    // nuevos, y libera su cupo del plan: se pregunta, como en obras y
    // proveedores. Reactivarlo no quita nada y no se pregunta.
    if (
      e.active &&
      !this.preguntar(
        `¿Desactivar a ${e.full_name}?

` +
          'Deja de aparecer para marcar y en los periodos nuevos. ' +
          'Su historial se conserva y se puede volver a activar.',
      )
    ) {
      return;
    }
    this.api.setActive(e.id, !e.active).subscribe({
      next: (updated) =>
        this.data.update((d) =>
          d ? { ...d, results: d.results.map((r) => (r.id === updated.id ? updated : r)) } : d,
        ),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  // ───────── tarifas ─────────
  protected openRates(e: Employee): void {
    this.formOpen.set(false);
    this.ratesFor.set(e);
    this.rateError.set(null);
    this.rateForm.reset({ rate: '', effective_from: new Date().toISOString().slice(0, 10) });
    this.api.rates(e.id).subscribe((r) => this.rates.set(r));
  }

  protected closeRates(): void {
    this.ratesFor.set(null);
  }

  protected addRate(): void {
    const e = this.ratesFor();
    if (!e) return;
    const { rate, effective_from } = this.rateForm.getRawValue();
    const value = String(rate).trim();
    if (value === '' || Number.isNaN(Number(value)) || Number(value) < 0) {
      return this.rateError.set('Ingresa una tarifa válida (cero o mayor).');
    }
    if (!effective_from) return this.rateError.set('Indica desde qué fecha rige.');
    this.rateError.set(null);
    this.api.addRate(e.id, value, effective_from).subscribe({
      next: () => {
        this.api.rates(e.id).subscribe((r) => this.rates.set(r));
        this.rateForm.patchValue({ rate: '' });
        this.load();
      },
      error: (err: unknown) => this.rateError.set(apiErrorMessage(err)),
    });
  }

  private load(): void {
    this.loading.set(true);
    this.error.set(null);
    const { search, active } = this.filters.getRawValue();
    this.api.list({ search, active, page: this.page() }).subscribe({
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
