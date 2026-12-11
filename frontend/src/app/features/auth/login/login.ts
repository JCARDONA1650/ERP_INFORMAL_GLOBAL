import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { safeReturnUrl } from '../../../core/auth/auth.guards';
import { AuthService } from '../../../core/auth/auth.service';
import { apiErrorMessage } from '../../../core/util/http-error';

import { AppFooter } from '../../../shared/footer/app-footer';
import { LangSwitch } from '../../../shared/lang-switch/lang-switch';
import { Logo } from '../../../shared/logo/logo';

@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule, RouterLink, Logo, AppFooter, LangSwitch],
  templateUrl: './login.html',
  styleUrl: './login.scss',
})
export class Login {
  private readonly fb = inject(FormBuilder);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);

  protected readonly form = this.fb.nonNullable.group({
    username: ['', [Validators.required]],
    password: ['', [Validators.required]],
  });

  protected submit(): void {
    if (this.form.invalid || this.loading()) {
      this.form.markAllAsTouched();
      return;
    }
    this.loading.set(true);
    this.error.set(null);

    const { username, password } = this.form.getRawValue();
    this.auth.login(username.trim(), password).subscribe({
      next: () => {
        const target = safeReturnUrl(this.route.snapshot.queryParamMap.get('returnUrl'));
        void this.router.navigateByUrl(target);
      },
      error: (err: unknown) => {
        this.loading.set(false);
        this.form.controls.password.reset();
        this.error.set(this.messageFor(err));
      },
    });
  }

  /**
   * Qué se le dice a quien no pudo entrar.
   *
   * Solo se habla de conexión cuando de verdad no la hubo (`status 0`). Antes
   * cualquier respuesta que no fuera 401 o 429 caía aquí, y a quien tenía el
   * usuario desactivado la pantalla le decía que el servidor no respondía: el
   * servidor había respondido, y con el motivo exacto. La persona se quedaba
   * esperando a que «volviera» algo que nunca se cayó, en vez de hablar con su
   * administrador, que era lo que tenía que hacer.
   *
   * El resto lo explica el servidor —desactivado, sin empresa activa, tope de
   * intentos con su espera— y aquí solo se repite: un mensaje en dos sitios
   * acaba diciendo dos cosas distintas.
   */
  private messageFor(err: unknown): string {
    if (!(err instanceof HttpErrorResponse) || err.status === 0) {
      return 'No se pudo conectar con el servidor. Inténtalo de nuevo.';
    }
    if (err.status === 401) return 'Usuario o contraseña inválidos.';
    if (err.status === 502 || err.status === 503 || err.status === 504) {
      // El servidor está caído o detrás de un proxy que no lo alcanza. No es
      // «no hay conexión» —la red funciona— ni un problema de la contraseña:
      // es que no hay nadie al otro lado, y volver a teclear no arregla nada.
      return 'El servidor no está respondiendo. Inténtalo de nuevo en un momento.';
    }
    if (err.status >= 500) {
      // Un 500 **sí** respondió: hay alguien al otro lado y algo se rompió
      // dentro. Decir que «no está respondiendo» mandaría a esperar a que
      // volviera algo que nunca se fue, y el fallo seguiría ahí mañana.
      return 'Algo falló en el servidor. Inténtalo de nuevo y, si se repite, avísanos.';
    }
    if (err.status === 429) {
      // El servidor dice cuánto hay que esperar, y lo dice bien; si la
      // respuesta llega sin cuerpo (un proxy de por medio), al menos se dice lo
      // que pasó y no que no hay servidor.
      return apiErrorMessage(err, 'Demasiados intentos. Espera un momento e inténtalo de nuevo.');
    }
    return apiErrorMessage(err, 'No se pudo ingresar. Inténtalo de nuevo.');
  }
}
