/** Modelos espelhando `shared/contracts/` (backend). */

/** Regime tributario da empresa. */
export type RegimeTributario = 'REAL' | 'PRESUMIDO';

/** Situacao cadastral da empresa. */
export type SituacaoEmpresa = 'ATIVA' | 'INATIVA' | 'SUSPENSA';

/** Empresa da carteira. */
export interface Empresa {
  id: string;
  cnpj: string;
  razaoSocial: string;
  nomeFantasia: string | null;
  inscricaoEstadual: string | null;
  uf: string;
  municipio: string;
  regimeTributario: RegimeTributario;
  situacao: SituacaoEmpresa;
  contadorResponsavel: string | null;
  dataAbertura: string | null;
  criadaEm: string;
  atualizadaEm: string;
}

/** Pagina de resultados. */
export interface Pagina<T> {
  itens: T[];
  pagina: number;
  tamanho: number;
  total: number;
}

/** Etapa do processamento de uma empresa. */
export type EtapaProcessamento =
  | 'NA_FILA'
  | 'LENDO_SPED'
  | 'PARSEANDO_SPED'
  | 'LENDO_XML'
  | 'CRUZANDO_XML'
  | 'CALCULANDO_CIAP'
  | 'CONCLUIDA'
  | 'COM_ALERTA'
  | 'ERRO';

/** Situacao agregada do processamento. */
export type StatusProcessamento =
  'PENDENTE' | 'EM_PROCESSAMENTO' | 'CONCLUIDO' | 'COM_ALERTA' | 'ERRO';

/** Progresso de uma empresa (payload do evento SSE). */
export interface ProgressoEmpresa {
  schemaVersion: number;
  cnpj: string;
  competencia: string | null;
  etapa: EtapaProcessamento;
  status: StatusProcessamento;
  percentual: number;
  itensTotal: number | null;
  itensProcessados: number | null;
  divergencias: number | null;
  mensagem: string | null;
  erroTexto: string | null;
  atualizadoEm: string;
  versao: number;
}

/** Contadores agregados do processamento. */
export interface ResumoProcessamento {
  totalEmpresas: number;
  pendentes: number;
  emProcessamento: number;
  concluidas: number;
  comAlerta: number;
  comErro: number;
  percentualConcluido: number;
  atualizadoEm: string;
}

/** Divergencia de imobilizado detectado no cruzamento SPED x XML. */
export interface DivergenciaImobilizado {
  id: string;
  cnpj: string;
  chaveNfe: string;
  numItem: number;
  codProd: string;
  ncm: string;
  cfop: string;
  descricao: string | null;
  valorItem: number;
  competencia: string;
  tipo: string;
  severidade: string;
  confianca: number;
  impactoFiscalEstimado: number | null;
  detectadoEm: string;
}
