"""Entidade de dominio: empresa da carteira do escritorio de contabilidade."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from domain.entities.regime_vigencia import RegimeTributario
from domain.value_objects.cnpj import CNPJ

SITUACAO_ATIVA = "ATIVA"
SITUACAO_INATIVA = "INATIVA"
SITUACAO_SUSPENSA = "SUSPENSA"

SITUACOES_VALIDAS = frozenset({SITUACAO_ATIVA, SITUACAO_INATIVA, SITUACAO_SUSPENSA})


@dataclass(frozen=True)
class Empresa:
    """Empresa cliente do escritorio.

    Entidade imutavel: alteracoes produzem uma nova instancia via `com_*`.
    """

    id: str
    cnpj: CNPJ
    razao_social: str
    nome_fantasia: str | None
    inscricao_estadual: str | None
    uf: str
    municipio: str
    regime_tributario: RegimeTributario
    situacao: str
    contador_responsavel: str | None
    data_abertura: date | None
    criada_em: date
    atualizada_em: date

    def __post_init__(self) -> None:
        if self.situacao not in SITUACOES_VALIDAS:
            raise ValueError(
                f"situacao invalida: {self.situacao!r}. Use uma de {sorted(SITUACOES_VALIDAS)}"
            )
        if not self.razao_social.strip():
            raise ValueError("razao social nao pode ser vazia")

    @property
    def esta_ativa(self) -> bool:
        """Informa se a empresa esta ativa na carteira."""
        return self.situacao == SITUACAO_ATIVA

    def com_dados_atualizados(
        self,
        *,
        razao_social: str | None = None,
        nome_fantasia: str | None = None,
        inscricao_estadual: str | None = None,
        uf: str | None = None,
        municipio: str | None = None,
        regime_tributario: RegimeTributario | None = None,
        situacao: str | None = None,
        contador_responsavel: str | None = None,
        data_abertura: date | None = None,
        atualizada_em: date | None = None,
    ) -> Empresa:
        """Devolve uma nova instancia com os campos informados substituidos.

        Argumentos omitidos permanecem inalterados.
        """
        return replace(
            self,
            razao_social=razao_social if razao_social is not None else self.razao_social,
            nome_fantasia=nome_fantasia if nome_fantasia is not None else self.nome_fantasia,
            inscricao_estadual=(
                inscricao_estadual if inscricao_estadual is not None else self.inscricao_estadual
            ),
            uf=uf if uf is not None else self.uf,
            municipio=municipio if municipio is not None else self.municipio,
            regime_tributario=(
                regime_tributario if regime_tributario is not None else self.regime_tributario
            ),
            situacao=situacao if situacao is not None else self.situacao,
            contador_responsavel=(
                contador_responsavel
                if contador_responsavel is not None
                else self.contador_responsavel
            ),
            data_abertura=data_abertura if data_abertura is not None else self.data_abertura,
            atualizada_em=atualizada_em if atualizada_em is not None else self.atualizada_em,
        )
