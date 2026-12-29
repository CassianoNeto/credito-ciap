import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';

import { ApiService } from '@core/api/api.service';
import { DivergenciaImobilizado } from '@core/models/modelos';
import { TabelaDivergenciasComponent } from '@shared/components/tabela-divergencias.component';

/**
 * Cruzamento SPED x XML: imobilizados nao escriturados detectados.
 *
 * Cada linha e um **candidato** a imobilizado omitido, com a evidencia
 * (chave da NF-e, item, NCM, CFOP e valor) para o contador auditar.
 */
@Component({
  selector: 'app-matching',
  standalone: true,
  imports: [TabelaDivergenciasComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="feature">
      <h1>Cruzamento</h1>
      <p class="subtitulo">Candidatos a bem de uso adquirido sem escrituracao no Bloco G.</p>

      <app-tabela-divergencias [divergencias]="divergencias()" />
    </section>
  `,
  styles: [
    `
      .subtitulo {
        color: var(--cor-suave);
        font-size: 0.85rem;
      }
    `,
  ],
})
export class MatchingComponent {
  private readonly api = inject(ApiService);

  /** Divergencias detectadas no cruzamento. */
  readonly divergencias = signal<DivergenciaImobilizado[]>([]);

  constructor() {
    this.carregar();
  }

  /** Carrega as divergencias do cruzamento. */
  carregar(): void {
    this.api
      .listarDivergencias({ severidade: 'ALERTA' })
      .subscribe((itens) => this.divergencias.set(itens));
  }
}
