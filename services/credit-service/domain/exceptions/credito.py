"""Excecoes de dominio do credit-service.

Erros de regra de negocio da apuracao do credito de ICMS sobre imobilizado.
Todos sao traduzidos em HTTP pelo handler global de `core/errors.py`, com
codigo estavel no payload.
"""

from __future__ import annotations


class ErroDominio(Exception):
    """Base de todos os erros de regra de negocio."""

    codigo: str = "ERRO_DOMINIO"

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class CompetenciaInvalida(ErroDominio):
    """Competencia fora do padrao AAAA-MM (ano 2000..2100, mes 1..12)."""

    codigo = "COMPETENCIA_INVALIDA"


class IndiceParticipacaoInvalido(ErroDominio):
    """Indice de participacao fora da faixa 0..1 ou com denominador invalido."""

    codigo = "INDICE_PARTICIPACAO_INVALIDO"

    def __init__(self, motivo: str) -> None:
        super().__init__(f"Indice de participacao invalido: {motivo}")
        self.motivo = motivo


class ParametroTributarioNaoEncontrado(ErroDominio):
    """Parametro tributario ausente para a UF/regime/vigencia consultada.

    O projeto proibe assumir 0 silencioso (regra 02): a ausencia do
    parametro e um erro explicito, jamais um zero.
    """

    codigo = "PARAMETRO_TRIBUTARIO_NAO_ENCONTRADO"

    def __init__(self, *, tipo: str, uf: str, regime: str, data: str) -> None:
        super().__init__(
            f"Parametro tributario {tipo} nao encontrado para "
            f"uf={uf}, regime={regime}, vigencia em {data}"
        )
        self.tipo = tipo
        self.uf = uf
        self.regime = regime
        self.data = data


class ParcelaCiapInvalida(ErroDominio):
    """Parcela fora da faixa 1..48."""

    codigo = "PARCELA_CIAP_INVALIDA"


class BemSemValorTotal(ErroDominio):
    """Bem sem valor total no cadastro 0300: nao ha como calcular o indice.

    O indice de participacao e `vl_icms_bem / vl_total_bem`; sem o valor
    total o indice e indeterminado - e erro explicito, nunca 0 silencioso.
    """

    codigo = "BEM_SEM_VALOR_TOTAL"

    def __init__(self, cod_ind_bem: str) -> None:
        super().__init__(f"Bem {cod_ind_bem} sem valor total no cadastro 0300")
        self.cod_ind_bem = cod_ind_bem


class ApuracaoInconsistente(ErroDominio):
    """Movimentacao do Bloco G que nao pode ser apurada (bem sem entrada, etc)."""

    codigo = "APURACAO_INCONSISTENTE"


class SaldoNaoApurado(ErroDominio):
    """Competencia ainda nao apurada para o CNPJ informado."""

    codigo = "SALDO_NAO_APURADO"

    def __init__(self, *, cnpj: str, competencia: str) -> None:
        super().__init__(f"Credito nao apurado para {cnpj} na competencia {competencia}")
        self.cnpj = cnpj
        self.competencia = competencia
