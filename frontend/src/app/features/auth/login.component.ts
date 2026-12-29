import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';

import { SessaoService } from '@core/services/sessao.service';

/**
 * Tela de login.
 *
 * A autenticacao e OIDC-compativel: o `auth-service` emite o JWT e o front
 * guarda a **resposta** da autenticacao. O token **nao** vai para
 * `localStorage` (risco de XSS) — fica em memoria.
 */
@Component({
  selector: 'app-login',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="login">
      <h1>Entrar</h1>

      <form [formGroup]="formulario" (ngSubmit)="entrar()">
        <label for="usuario">Usuario</label>
        <input id="usuario" type="text" formControlName="usuario" autocomplete="username" />

        <label for="senha">Senha</label>
        <input id="senha" type="password" formControlName="senha" autocomplete="current-password" />

        <button type="submit" [disabled]="formulario.invalid || carregando()">
          {{ carregando() ? 'Entrando...' : 'Entrar' }}
        </button>
      </form>

      @if (erro()) {
        <p class="login__erro" role="alert">{{ erro() }}</p>
      }
    </section>
  `,
  styles: [
    `
      .login {
        max-width: 22rem;
      }

      .login__erro {
        color: var(--cor-erro);
        font-size: 0.85rem;
      }
    `,
  ],
})
export class LoginComponent {
  private readonly fb = inject(FormBuilder);
  private readonly sessao = inject(SessaoService);

  /** Em carregamento (evita duplo envio). */
  readonly carregando = signal(false);

  /** Mensagem de erro exibida ao usuario. */
  readonly erro = signal<string | null>(null);

  readonly formulario = this.fb.nonNullable.group({
    usuario: [''],
    senha: [''],
  });

  /** Autentica contra o `auth-service` (via gateway). */
  async entrar(): Promise<void> {
    if (this.formulario.invalid || this.carregando()) {
      return;
    }

    this.carregando.set(true);
    this.erro.set(null);

    const { usuario, senha } = this.formulario.getRawValue();

    try {
      await this.sessao.entrar(usuario, senha);
    } catch (erro: unknown) {
      this.erro.set(erro instanceof Error ? erro.message : 'Falha ao autenticar');
    } finally {
      this.carregando.set(false);
    }
  }
}
