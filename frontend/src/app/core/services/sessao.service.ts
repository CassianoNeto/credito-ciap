import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';

import { ApiService } from '@core/api/api.service';

/**
 * Sessao do usuario.
 *
 * O token vive **apenas em memoria** (signal): nao va para `localStorage`,
 * `sessionStorage` nem cookie — o alvo do XSS. Recarregar a pagina exige
 * novo login (aceitavel no MVP; depois: cookie `HttpOnly` + refresh token).
 */
@Injectable({ providedIn: 'root' })
export class SessaoService {
  private readonly router = inject(Router);
  private readonly api = inject(ApiService);

  /** Token de acesso corrente (null = anonimo). */
  readonly token = signal<string | null>(null);

  /** Usuario autenticado? */
  readonly autenticado = computed(() => this.token() !== null);

  /**
   * Autentica e guarda o token.
   *
   * @param usuario Login do usuario.
   * @param senha Senha do usuario.
   */
  async entrar(usuario: string, senha: string): Promise<void> {
    const resposta = await fetch(`${this.api.baseUrl()}/oauth/token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: usuario, password: senha }),
    });

    if (!resposta.ok) {
      throw new Error('Credenciais invalidas');
    }

    const corpo = (await resposta.json()) as { access_token: string };
    this.token.set(corpo.access_token);
    await this.router.navigate(['/dashboard']);
  }

  /** Encerra a sessao e volta para a tela de login. */
  async sair(): Promise<void> {
    const token = this.token();
    this.token.set(null);

    if (token) {
      await fetch(`${this.api.baseUrl()}/oauth/revoke`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token }),
      }).catch(() => undefined);
    }

    await this.router.navigate(['/login']);
  }
}
