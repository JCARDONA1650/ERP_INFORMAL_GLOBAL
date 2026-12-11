import { Component, ElementRef, OnDestroy, OnInit, inject, signal, viewChild } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';

import {
  Letterhead,
  LetterheadImage,
  LetterheadService,
} from '../../core/reports/letterhead.service';
import { apiErrorMessage } from '../../core/util/http-error';
import { PageHeader } from '../../shared/page-header/page-header';

/**
 * El membrete: cómo se ve lo que la empresa descarga.
 *
 * A la izquierda lo que se configura; a la derecha, **el PDF de verdad** con
 * datos inventados. Una maqueta en HTML se vería distinta del documento y
 * acabaríamos arreglando la vista previa en vez del archivo que se entrega.
 *
 * No es un editor de plantillas: no se mueven cajas ni se eligen tipografías.
 * Se cargan unos datos y el membrete se arma solo.
 */
@Component({
  selector: 'app-letterhead-page',
  imports: [ReactiveFormsModule, PageHeader],
  template: `
    <app-page-header
      title="Membrete"
      subtitle="El logo, los datos y la firma con los que salen los documentos que se descargan."
    >
      <button actions class="btn btn--primary" type="button" [disabled]="guardando()" (click)="guardar()">
        Guardar
      </button>
    </app-page-header>

    @if (error(); as mensaje) {
      <p class="alert" role="alert">{{ mensaje }}</p>
    }
    @if (ok(); as mensaje) {
      <p class="notice notice--ok" role="status">{{ mensaje }}</p>
    }

    <div class="membrete">
      <form class="panel membrete__form" [formGroup]="form" (submit)="guardar($event)">
        <h2>La cabecera</h2>
        <p class="muted">
          Arriba va siempre el nombre de la empresa. Debajo, estas líneas: si las dejas
          vacías se usan el documento, la dirección y el contacto que ya tiene la empresa.
        </p>

        <label>
          Líneas de la cabecera
          <textarea rows="3" formControlName="header_lines" placeholder="Una por renglón"></textarea>
          @if (!form.controls.header_lines.value && datos()?.header_preview?.length) {
            <small class="muted">Ahora mismo sale: {{ datos()!.header_preview.join(' · ') }}</small>
          }
        </label>

        <div class="form-row">
          <label>
            Color de acento
            <input type="color" formControlName="accent_color" />
            <small class="muted">La línea de la cabecera y el encabezado de las tablas.</small>
          </label>
          <label class="form-row__grow">
            Texto del pie
            <input type="text" maxlength="200" formControlName="footer_text" />
            <small class="muted">Si lo dejas vacío sale el nombre de la empresa.</small>
          </label>
        </div>

        <h3>Logo</h3>
        <div class="form-row">
          <button class="btn btn--ghost" type="button" [disabled]="subiendo() === 'logo'" (click)="elegir('logo')">
            {{ subiendo() === 'logo' ? 'Subiendo…' : datos()?.has_logo ? 'Cambiar logo' : 'Subir logo' }}
          </button>
          @if (datos()?.has_logo) {
            <button class="btn btn--ghost" type="button" (click)="quitar('logo')">Quitar logo</button>
          }
          <small class="muted">PNG o JPG, hasta 2 MB y 3000 px de lado.</small>
        </div>

        <h3>Firma</h3>
        <p class="muted">
          Sale <strong>solo en los desprendibles de nómina</strong>. Es una firma escaneada,
          como la de un papel: <strong>no es una firma digital</strong> y no tiene su validez.
          Si no subes imagen, queda el renglón para firmar a mano.
        </p>

        <div class="form-row">
          <label class="form-row__grow">
            Quién firma
            <input type="text" maxlength="120" formControlName="signature_name" />
          </label>
          <label class="form-row__grow">
            Su cargo
            <input type="text" maxlength="120" formControlName="signature_title" />
          </label>
        </div>

        <div class="form-row">
          <button
            class="btn btn--ghost"
            type="button"
            [disabled]="subiendo() === 'signature_image'"
            (click)="elegir('signature_image')"
          >
            {{
              subiendo() === 'signature_image'
                ? 'Subiendo…'
                : datos()?.has_signature
                  ? 'Cambiar firma'
                  : 'Subir firma'
            }}
          </button>
          @if (datos()?.has_signature) {
            <button class="btn btn--ghost" type="button" (click)="quitar('signature_image')">
              Quitar firma
            </button>
          }
          <label class="check">
            <input type="checkbox" formControlName="show_signature_in_payroll" />
            Firmar los desprendibles de nómina
          </label>
        </div>
      </form>

      <section class="panel membrete__vista" aria-label="Vista previa">
        <h2>Así queda</h2>
        <p class="muted">
          Es el documento de verdad, no una imitación. Los nombres y las cifras
          son inventados.
        </p>
        @if (vista(); as url) {
          <iframe class="membrete__pdf" [src]="url" title="Vista previa del membrete"></iframe>
        } @else {
          <p class="empty">{{ cargandoVista() ? 'Generando la muestra…' : 'No se pudo generar la muestra.' }}</p>
        }
        <div class="actions">
          <button class="btn btn--ghost btn--sm" type="button" (click)="refrescarVista()">
            Actualizar la muestra
          </button>
        </div>
      </section>
    </div>

    <input
      #archivo
      type="file"
      class="oculto"
      accept="image/png,image/jpeg,image/webp"
      (change)="subir($event)"
    />
  `,
  styles: `
    .membrete {
      display: grid;
      gap: 1rem;
      grid-template-columns: minmax(20rem, 1fr) minmax(22rem, 1.1fr);
      align-items: start;
    }
    @media (max-width: 960px) {
      .membrete {
        grid-template-columns: 1fr;
      }
    }
    .membrete__form h3 {
      margin: 1.1rem 0 0.4rem;
    }
    .membrete__pdf {
      width: 100%;
      height: 32rem;
      border: 1px solid var(--border, #d8dde3);
      border-radius: 4px;
      background: #fff;
    }
    label.check {
      flex-direction: row;
      align-items: center;
      gap: 0.4rem;
    }
    input[type='color'] {
      width: 4rem;
      height: 2.1rem;
      padding: 0.15rem;
    }
    .oculto {
      position: absolute;
      width: 1px;
      height: 1px;
      opacity: 0;
      pointer-events: none;
    }
  `,
})
export class LetterheadPage implements OnInit, OnDestroy {
  private readonly fb = inject(FormBuilder);
  private readonly api = inject(LetterheadService);
  private readonly sanitizer = inject(DomSanitizer);

  protected readonly datos = signal<Letterhead | null>(null);
  protected readonly vista = signal<SafeResourceUrl | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly ok = signal<string | null>(null);
  protected readonly guardando = signal(false);
  protected readonly cargandoVista = signal(false);
  protected readonly subiendo = signal<LetterheadImage | null>(null);

  private readonly archivo = viewChild.required<ElementRef<HTMLInputElement>>('archivo');
  private paraSubir: LetterheadImage | null = null;
  private urlActual: string | null = null;

  protected readonly form = this.fb.nonNullable.group({
    header_lines: '',
    accent_color: '#2F6FB0',
    footer_text: '',
    signature_name: '',
    signature_title: '',
    show_signature_in_payroll: true,
  });

  constructor() {
    this.form.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => {
      this.error.set(null);
      this.ok.set(null);
    });
  }

  ngOnInit(): void {
    this.api.get().subscribe({
      next: (d) => this.recibir(d),
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
    this.refrescarVista();
  }

  ngOnDestroy(): void {
    this.soltarVista();
  }

  private recibir(d: Letterhead): void {
    this.datos.set(d);
    this.form.patchValue(
      {
        header_lines: d.header_lines,
        // El selector de color exige minúsculas: con «#2F6FB0» se queda en negro.
        accent_color: d.accent_color.toLowerCase(),
        footer_text: d.footer_text,
        signature_name: d.signature_name,
        signature_title: d.signature_title,
        show_signature_in_payroll: d.show_signature_in_payroll,
      },
      { emitEvent: false },
    );
  }

  // ── guardar ──

  protected guardar(evento?: Event): void {
    evento?.preventDefault();
    this.guardando.set(true);
    this.error.set(null);
    this.api.save(this.form.getRawValue()).subscribe({
      next: (d) => {
        this.guardando.set(false);
        this.recibir(d);
        this.ok.set('Membrete guardado.');
        this.refrescarVista();
      },
      error: (err: unknown) => {
        this.guardando.set(false);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  // ── imágenes ──

  protected elegir(campo: LetterheadImage): void {
    this.paraSubir = campo;
    const input = this.archivo().nativeElement;
    input.value = '';
    input.click();
  }

  protected subir(evento: Event): void {
    const input = evento.target as HTMLInputElement;
    const archivo = input.files?.[0];
    const campo = this.paraSubir;
    if (!archivo || !campo) return;

    this.subiendo.set(campo);
    this.error.set(null);
    this.api.upload(campo, archivo).subscribe({
      next: (d) => {
        this.subiendo.set(null);
        this.paraSubir = null;
        this.recibir(d);
        this.refrescarVista();
      },
      error: (err: unknown) => {
        this.subiendo.set(null);
        this.paraSubir = null;
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  protected quitar(campo: LetterheadImage): void {
    this.api.remove(campo).subscribe({
      next: (d) => {
        this.recibir(d);
        this.refrescarVista();
      },
      error: (err: unknown) => this.error.set(apiErrorMessage(err)),
    });
  }

  // ── la muestra ──

  protected refrescarVista(): void {
    this.cargandoVista.set(true);
    this.api.preview().subscribe({
      next: (pdf) => {
        this.cargandoVista.set(false);
        this.soltarVista();
        this.urlActual = URL.createObjectURL(pdf);
        this.vista.set(this.sanitizer.bypassSecurityTrustResourceUrl(this.urlActual));
      },
      error: (err: unknown) => {
        this.cargandoVista.set(false);
        this.vista.set(null);
        this.error.set(apiErrorMessage(err));
      },
    });
  }

  /** Cada muestra es un archivo en memoria: si no se suelta, se acumulan. */
  private soltarVista(): void {
    if (this.urlActual) {
      URL.revokeObjectURL(this.urlActual);
      this.urlActual = null;
    }
  }
}
