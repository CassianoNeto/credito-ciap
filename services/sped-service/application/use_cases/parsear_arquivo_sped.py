"""Caso de uso: parsear o conteudo de um arquivo SPED Fiscal e persistir.

Pipeline (executado linha-a-linha, **sem carregar o arquivo inteiro**):

1. Iterar as linhas do arquivo em chunks.
2. Para cada linha:
   a. Despachar pelo tipo (0000, 0300, 0305, G110, G125, G130, G140, C100, C170).
   b. Tipo desconhecido -> `SpedRegistroDesconhecido` (aborta o arquivo).
   c. Linha malformada -> `SpedFormatoInvalido` (aborta o arquivo).
   d. Chave NFe com DV invalido -> acumula em `erros` (nao aborta).
   e. Buffer do tipo correspondente (ate `tamanho_lote`).
3. Quando o lote enche (ou chega ao fim do arquivo) -> `flush` em uma
   unica transacao.
4. Devolver `ParsearArquivoSpedResultado` com totais e erros.

O layout EFD e **posicional**: o 0305 pertence ao 0300 anterior e o C170
pertence ao C100 anterior. Como o caso de uso enxerga o fluxo inteiro do
arquivo, e ele quem resolve esses vinculos.

O caso de uso NAO conhece HTTP, SQLAlchemy ou MinIO. Toda dependencia e
injetada via construtor (DI na borda).
"""

from __future__ import annotations

import logging

from contracts.sped.processar_response import ErroProcessamento
from contracts.sped.registros import (
    Registro0000,
    Registro0300,
    Registro0305,
    RegistroC100,
    RegistroC170,
    RegistroG110,
    RegistroG125,
    RegistroG130,
)

from application.dto.sped_dto import (
    ComponenteBemPendente,
    ItemNotaPendente,
    LotePersistenciaSped,
    ParsearArquivoSpedComando,
    ParsearArquivoSpedResultado,
)
from application.ports.repositorio import (
    GeradorId,
    Relogio,
    RepositorioRegistrosSped,
)
from domain.exceptions.sped import (
    CNPJNaoConfere,
    SpedFormatoInvalido,
    SpedRegistroDesconhecido,
)
from domain.services.iterador_linhas import iterar_linhas
from domain.services.parser_linha_sped import parsear_linha, tipo_registro
from domain.value_objects.chave_nfe import tentar_chave_nfe

logger = logging.getLogger(__name__)


class ParsearArquivoSpedUseCase:
    """Parseia o conteudo bruto de um arquivo SPED e persiste no SQLite do CNPJ."""

    def __init__(
        self,
        *,
        repositorio: RepositorioRegistrosSped,
        relogio: Relogio,
        gerador_id: GeradorId,
        tamanho_lote: int = 2_000,
    ) -> None:
        self._repositorio = repositorio
        self._relogio = relogio
        self._gerador_id = gerador_id
        self._tamanho_lote = tamanho_lote

    async def execute(self, comando: ParsearArquivoSpedComando) -> ParsearArquivoSpedResultado:
        """Parseia o arquivo SPED em streaming e persiste em lotes."""
        lote = LotePersistenciaSped()
        erros: list[ErroProcessamento] = []
        contexto = _ContextoPosicional()

        itens_total = 0
        itens_processados = 0
        cnpj_arquivo: str | None = None

        for numero_linha, linha in enumerate(iterar_linhas(comando.arquivo_bytes), start=1):
            try:
                registro = parsear_linha(linha)
            except SpedFormatoInvalido as exc:
                raise SpedFormatoInvalido(
                    f"{exc.motivo} (linha {numero_linha})",
                    trecho=exc.trecho,
                ) from exc

            itens_total += 1
            tipo = tipo_registro(linha)
            self._encaminhar_registro(
                registro=registro,
                tipo=tipo,
                lote=lote,
                contexto=contexto,
                numero_linha=numero_linha,
                erros=erros,
            )

            # Confere o CNPJ do 0000 com o CNPJ do request (aborta se diferente).
            if isinstance(registro, Registro0000) and cnpj_arquivo is None:
                cnpj_arquivo = registro.cnpj
                if cnpj_arquivo != comando.cnpj:
                    raise CNPJNaoConfere(comando.cnpj, cnpj_arquivo)

            # Flush quando o lote enche.
            if self._lote_cheio(lote):
                n = await self._repositorio.flush(comando.cnpj, comando.competencia, lote)
                itens_processados += n
                lote.limpar()

        # Flush final (se sobrou algo).
        if not lote.vazio():
            n = await self._repositorio.flush(comando.cnpj, comando.competencia, lote)
            itens_processados += n

        logger.info(
            "SPED processado",
            extra={
                "cnpj": comando.cnpj,
                "competencia": comando.competencia,
                "itens_total": itens_total,
                "itens_processados": itens_processados,
                "erros": len(erros),
                "trace_id": comando.trace_id,
            },
        )

        return ParsearArquivoSpedResultado(
            cnpj=comando.cnpj,
            competencia=comando.competencia,
            versao_final=itens_total,
            itens_total=itens_total,
            itens_processados=itens_processados,
            erros=erros,
            mensagem=("Arquivo SPED processado com avisos" if erros else "Arquivo SPED processado"),
        )

    def _encaminhar_registro(
        self,
        *,
        registro: object,
        tipo: str,
        lote: LotePersistenciaSped,
        contexto: _ContextoPosicional,
        numero_linha: int,
        erros: list[ErroProcessamento],
    ) -> None:
        """Encaminha o registro para o buffer do tipo correspondente.

        Para G130/G140/C100, valida a chave NFe. Em caso de DV invalido,
        registra um erro nao-abortivo e **descarta** o registro (a regra
        do projeto e: parse continua, chave invalida nao bloqueia o
        arquivo).
        """
        if isinstance(registro, Registro0000):
            lote.registros_0000.append(registro)
            return
        if isinstance(registro, Registro0300):
            lote.bens_cadastro.append(registro)
            contexto.cod_item_atual = registro.cod_item
            return
        if isinstance(registro, Registro0305):
            self._encaminhar_componente(registro, contexto, lote, numero_linha, erros)
            return
        if isinstance(registro, RegistroG110):
            lote.ciap_saldos.append(registro)
            return
        if isinstance(registro, RegistroG125):
            lote.bens_movimentos.append(registro)
            return
        if isinstance(registro, RegistroG130):
            chave = self._validar_chave_nfe(registro.chave_nfe, numero_linha, erros)
            if chave is not None:
                lote.vinculos_bem_nfe.append(registro)
            return
        # RegistroG140 nao vai para lote nesta fase: ele e a vinculacao
        # bem-produto na NF-e e sera tratado pelo matching-service. Mantemos
        # a contabilidade via `itens_total` (passou pelo parser).
        if isinstance(registro, RegistroC100):
            self._encaminhar_nota(registro, contexto, lote, numero_linha, erros)
            return
        if isinstance(registro, RegistroC170):
            self._encaminhar_item_nota(registro, contexto, lote, numero_linha, erros)
            return
        # Defesa em profundidade: parser ja deve ter rejeitado.
        raise SpedRegistroDesconhecido(
            tipo, f"tipo nao mapeado pelo encaminhador (linha {numero_linha})"
        )

    def _encaminhar_componente(
        self,
        registro: Registro0305,
        contexto: _ContextoPosicional,
        lote: LotePersistenciaSped,
        numero_linha: int,
        erros: list[ErroProcessamento],
    ) -> None:
        """Vincula o componente 0305 ao bem pai (0300) e adiciona ao lote."""
        if contexto.cod_item_atual is None:
            erros.append(
                ErroProcessamento(
                    linha=numero_linha,
                    codigo="BEM_PAI_NAO_ENCONTRADO",
                    mensagem="Registro 0305 sem bem pai (0300) anterior no arquivo",
                )
            )
            return
        lote.bens_componentes.append(
            ComponenteBemPendente(
                cod_item=contexto.cod_item_atual,
                cod_item_comp=registro.cod_item_comp,
                qt_comp=registro.qt_comp,
            )
        )

    def _encaminhar_nota(
        self,
        registro: RegistroC100,
        contexto: _ContextoPosicional,
        lote: LotePersistenciaSped,
        numero_linha: int,
        erros: list[ErroProcessamento],
    ) -> None:
        """Valida a chave da nota C100 e prepara o contexto dos itens C170."""
        # Chave vazia so e permitida para COD_SIT=05 (numeracao inutilizada).
        if not registro.chave_nfe and registro.cod_sit != "05":
            erros.append(
                ErroProcessamento(
                    linha=numero_linha,
                    codigo="CHAVE_NFE_OBRIGATORIA",
                    mensagem="C100 com COD_SIT diferente de 05 exige CHV_NFE",
                )
            )
            contexto.chave_atual = None
            return
        if registro.chave_nfe:
            chave = self._validar_chave_nfe(registro.chave_nfe, numero_linha, erros)
            if chave is None:
                contexto.chave_atual = None
                return
            contexto.chave_atual = chave
        else:
            # COD_SIT=05: sem chave, os itens C170 nao tem como ser vinculados.
            contexto.chave_atual = None
        lote.notas_entrada.append(registro)

    def _encaminhar_item_nota(
        self,
        registro: RegistroC170,
        contexto: _ContextoPosicional,
        lote: LotePersistenciaSped,
        numero_linha: int,
        erros: list[ErroProcessamento],
    ) -> None:
        """Vincula o item C170 a nota C100 corrente e adiciona ao lote."""
        if contexto.chave_atual is None:
            erros.append(
                ErroProcessamento(
                    linha=numero_linha,
                    codigo="NOTA_NAO_ENCONTRADA",
                    mensagem="Registro C170 sem nota (C100) valida anterior no arquivo",
                )
            )
            return
        lote.notas_entrada_itens.append(
            ItemNotaPendente(
                chave_nfe=contexto.chave_atual,
                num_item=registro.num_item,
                cod_prod=registro.cod_prod,
                ncm=registro.ncm,
                cfop=registro.cfop,
                qtd=registro.qtd,
                vl_item=registro.vl_item,
                vl_icms=registro.vl_icms,
            )
        )

    @staticmethod
    def _validar_chave_nfe(
        chave: str, numero_linha: int, erros: list[ErroProcessamento]
    ) -> str | None:
        """Acumula erro nao-abortivo quando a chave NFe e invalida.

        Devolve a chave normalizada (sem DV invalido) ou `None` se invalida.
        """
        if not chave:
            return None
        normalizada = tentar_chave_nfe(chave)
        if normalizada is None:
            erros.append(
                ErroProcessamento(
                    linha=numero_linha,
                    codigo="CHAVE_NFE_INVALIDA",
                    mensagem=f"Chave de NF-e com DV invalido: {chave}",
                    trecho=chave[:20],
                )
            )
            return None
        return normalizada.valor

    def _lote_cheio(self, lote: LotePersistenciaSped) -> bool:
        """Informa se algum dos buffers do lote atingiu o tamanho maximo."""
        buffers = (
            lote.registros_0000,
            lote.bens_cadastro,
            lote.bens_componentes,
            lote.ciap_saldos,
            lote.bens_movimentos,
            lote.vinculos_bem_nfe,
            lote.notas_entrada,
            lote.notas_entrada_itens,
        )
        return any(len(buf) >= self._tamanho_lote for buf in buffers)


class _ContextoPosicional:
    """Estado posicional do fluxo do arquivo SPED.

    O layout EFD e hierarquico: os registros "filho" nao repetem a chave
    do "pai". Este objeto guarda o pai corrente enquanto o caso de uso
    percorre o arquivo.
    """

    __slots__ = ("chave_atual", "cod_item_atual")

    def __init__(self) -> None:
        self.cod_item_atual: str | None = None
        """Codigo do bem do ultimo registro 0300 lido."""

        self.chave_atual: str | None = None
        """Chave de acesso valida do ultimo registro C100 lido."""


__all__ = ["ErroProcessamento", "ParsearArquivoSpedUseCase", "SpedRegistroDesconhecido"]
