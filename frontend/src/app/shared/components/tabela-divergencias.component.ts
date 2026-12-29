import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { DivergenciaImobilizado } from '@core/models/modelos';

/**
 * Tabela de divergencias de imobilizado.
 *
 * Componente **de apresentacao**: recebe os dados por `input()` e nao fala
 * com a API. Reutilizado pelas telas de analise e de cruzamento.
 */
@Component({
  selector: 'app-tabela-divergencias',
  standalone: true,
  imports: [DecimalPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <table class="tabela">
      <thead>
        <tr>
          <th>CNPJ</th>
          <th>NCM</th>
          <th>CFOP</th>
          <th>Item</th>
          <th>Valor</th>
          <th>Tipo</th>
          <th>Severidade</th>
        </tr>
      </thead>
      <tbody>
        @for (divergencia of divergencias(); track divergencia.id) {
          <tr>
            <td>{{ divergencia.cnpj }}</td>
            <td>{{ divergencia.ncm }}</td>
            <td>{{ divergencia.cfop }}</td>
            <td>{{ divergencia.codProd }}</td>
            <td class="numero">{{ divergencia.valorItem | number: '1.2-2' }}</td>
            <td>{{ divergencia.tipo }}</td>
            <td>{{ divergencia.severidade }}</td>
          </tr>
        } @empty {
          <tr>
            <td colspan="7" class="vazio">Nenhuma divergencia no filtro atual.</td>
          </tr>
        }
      </tbody>
    </table>
  `,
  styles: [
    `
      .tabela {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.85rem;
      }

      th,
      td {
        padding: 0.4rem 0.6rem;
        text-align: left;
        border-bottom: 1px solid var(--cor-borda);
      }

      th {
        color: var(--cor-suave);
        font-weight: 600;
      }

      .numero {
        text-align: right;
        font-variant-numeric: tabular-nums;
      }
    `,
  ],
})
export class TabelaDivergenciasComponent {
  /** Divergencias exibidas na tabela. */
  readonly divergencias = input.required<DivergenciaImobilizado[]>();
}
