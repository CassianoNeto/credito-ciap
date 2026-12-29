import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="app-shell">
      <header class="app-header">
        <span class="app-brand">Credito-CIAP</span>
        <span class="app-subtitle">Credito de ICMS sobre Imobilizado</span>
      </header>
      <main class="app-content">
        <router-outlet />
      </main>
    </div>
  `,
  styles: [
    `
      .app-shell {
        min-height: 100dvh;
        display: grid;
        grid-template-rows: auto 1fr;
        background: var(--cor-fundo);
        color: var(--cor-texto);
      }

      .app-header {
        display: flex;
        align-items: baseline;
        gap: 0.75rem;
        padding: 0.9rem 1.5rem;
        border-bottom: 1px solid var(--cor-borda);
        background: var(--cor-painel);
      }

      .app-brand {
        font-weight: 700;
        letter-spacing: 0.02em;
      }

      .app-subtitle {
        font-size: 0.8rem;
        color: var(--cor-suave);
      }

      .app-content {
        padding: 1.5rem;
        overflow: auto;
      }
    `,
  ],
})
export class AppComponent {}
