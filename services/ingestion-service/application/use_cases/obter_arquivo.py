"""Caso de uso: consultar um arquivo (e, opcionalmente, um lote) por id."""

from __future__ import annotations

from application.dto.ingestao_dto import ObterArquivoResultado, ObterLoteResultado
from application.ports.repositorio import RepositorioArquivo, RepositorioLoteXml
from domain.exceptions.ingestao import ArquivoNaoEncontrado, LoteNaoEncontrado


class ObterArquivoUseCase:
    """Devolve um arquivo pelo id."""

    def __init__(self, repositorio: RepositorioArquivo) -> None:
        self._repositorio = repositorio

    async def execute(self, arquivo_id: str) -> ObterArquivoResultado:
        """Busca o arquivo. Devolve o resultado (arquivo pode ser None)."""
        arquivo = await self._repositorio.obter_por_id(arquivo_id)
        return ObterArquivoResultado(arquivo=arquivo)


class ObterLoteUseCase:
    """Devolve um lote pelo id, com os arquivos que o compoem."""

    def __init__(
        self,
        repositorio_lote: RepositorioLoteXml,
        repositorio_arquivo: RepositorioArquivo,
    ) -> None:
        self._repositorio_lote = repositorio_lote
        self._repositorio_arquivo = repositorio_arquivo

    async def execute(self, lote_id: str) -> ObterLoteResultado:
        """Busca o lote e reidrata os arquivos."""
        lote_minimo = await self._repositorio_lote.obter_por_id(lote_id)
        if lote_minimo is None:
            raise LoteNaoEncontrado(lote_id)
        arquivos = await self._repositorio_arquivo.listar_por_lote(lote_id)
        return ObterLoteResultado(lote=lote_minimo.com_arquivos(arquivos))


__all__ = ["ArquivoNaoEncontrado", "ObterArquivoUseCase", "ObterLoteUseCase"]
