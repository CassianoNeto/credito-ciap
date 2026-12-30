"""CLI de ingestao por diretorio.

Varre um diretorio de inbox (formato `{cnpj}/{competencia}/{tipo}/{arquivo}`),
aplica o mesmo pipeline do caso de uso HTTP e move os arquivos processados
para `/data/processado/...` ou `/data/rejeitado/.../{codigo}/`.

Uso:
    python -m interfaces.cli.ingerir_diretorio \\
        --inbox /data/inbox \\
        --processados /data/processado \\
        --rejeitados /data/rejeitado \\
        [--intervalo-segundos 30]
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import shutil
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from contracts.ingestao.arquivo import TipoArquivo

from application.dto.ingestao_dto import RegistrarArquivoComando
from application.use_cases.registrar_arquivo import RegistrarArquivoUseCase
from domain.exceptions.ingestao import (
    ArquivoMuitoGrande,
    DestinoIndisponivel,
    EmpresaNaoCadastrada,
    ErroDominio,
    FormatoArquivoInvalido,
    RateLimitExcedido,
)
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia
from infrastructure.adapters.fonte_arquivo_local import FonteArquivoLocal

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Args:
    inbox: Path
    processados: Path
    rejeitados: Path
    intervalo_segundos: float


def _parse_args(argv: list[str] | None = None) -> Args:
    parser = argparse.ArgumentParser(description="Ingestao de arquivos por diretorio")
    parser.add_argument("--inbox", type=Path, required=True, help="Diretorio de inbox")
    parser.add_argument("--processados", type=Path, required=True, help="Destino OK")
    parser.add_argument(
        "--rejeitados", type=Path, required=True, help="Destino dos arquivos rejeitados"
    )
    parser.add_argument("--intervalo-segundos", type=float, default=30.0)
    args = parser.parse_args(argv)
    return Args(
        inbox=args.inbox,
        processados=args.processados,
        rejeitados=args.rejeitados,
        intervalo_segundos=args.intervalo_segundos,
    )


def _descobrir_arquivos(inbox: Path) -> Iterable[Path]:
    """Itera sobre arquivos novos no inbox (formato cnpj/competencia/tipo/arquivo)."""
    if not inbox.is_dir():
        return
    for caminho in sorted(inbox.rglob("*")):
        if caminho.is_file():
            yield caminho


def _interpretar_caminho(
    caminho: Path, inbox: Path
) -> tuple[CNPJ, Competencia, TipoArquivo, str] | None:
    """Extrai (cnpj, competencia, tipo, nome_original) do caminho relativo ao inbox."""
    relativo = caminho.relative_to(inbox)
    partes = relativo.parts
    if len(partes) != 4:
        return None
    cnpj_str, competencia_str, tipo_str, nome = partes
    try:
        cnpj = CNPJ(cnpj_str)
        competencia = Competencia.de_string(competencia_str)
        tipo = TipoArquivo(tipo_str)
    except (ValueError, KeyError):
        return None
    return cnpj, competencia, tipo, nome


async def _processar_um(
    caso: RegistrarArquivoUseCase,
    caminho: Path,
    args: Args,
) -> None:
    info = _interpretar_caminho(caminho, args.inbox)
    if info is None:
        _mover_rejeitado(caminho, args, "FORMATO_INVALIDO_INBOX")
        return
    cnpj, competencia, tipo, nome = info

    fonte = FonteArquivoLocal(caminho)
    comando = RegistrarArquivoComando(
        cnpj=cnpj,
        tipo=tipo,
        competencia=competencia,
        nome_original=nome,
        chunks=fonte.chunks(tamanho_chunk=1024 * 1024),
        tamanho_total=await fonte.tamanho_total(),
    )
    try:
        resultado = await caso.execute(comando, fonte=fonte)
    except FormatoArquivoInvalido:
        _mover_rejeitado(caminho, args, "FORMATO_ARQUIVO_INVALIDO")
        return
    except ArquivoMuitoGrande:
        _mover_rejeitado(caminho, args, "ARQUIVO_MUITO_GRANDE")
        return
    except RateLimitExcedido:
        logger.warning("rate limit atingido", extra={"cnpj": str(cnpj)})
        return
    except EmpresaNaoCadastrada:
        _mover_rejeitado(caminho, args, "EMPRESA_NAO_CADASTRADA")
        return
    except DestinoIndisponivel:
        _mover_rejeitado(caminho, args, "DESTINO_INDISPONIVEL")
        return
    except ErroDominio as exc:
        _mover_rejeitado(caminho, args, exc.codigo)
        return
    except Exception:
        logger.exception("falha inesperada no CLI", extra={"caminho": str(caminho)})
        return

    destino_dir = args.processados / str(cnpj) / competencia.valor / tipo.value
    destino_dir.mkdir(parents=True, exist_ok=True)
    shutil.move(str(caminho), str(destino_dir / nome))
    logger.info(
        "arquivo ingerido via CLI",
        extra={
            "cnpj": str(cnpj),
            "competencia": competencia.valor,
            "tipo": tipo.value,
            "arquivo_id": resultado.arquivo.id,
            "idempotente": resultado.idempotente,
        },
    )


def _mover_rejeitado(caminho: Path, args: Args, codigo: str) -> None:
    destino_dir = args.rejeitados / codigo
    destino_dir.mkdir(parents=True, exist_ok=True)
    shutil.move(str(caminho), str(destino_dir / caminho.name))
    logger.warning(
        "arquivo rejeitado",
        extra={"caminho": str(caminho), "codigo": codigo},
    )


async def executar_uma_varredura(caso: RegistrarArquivoUseCase, args: Args) -> int:
    """Processa todos os arquivos novos do inbox. Devolve a quantidade processada."""
    processados = 0
    for caminho in _descobrir_arquivos(args.inbox):
        await _processar_um(caso, caminho, args)
        processados += 1
    return processados


async def executar_loop(caso: RegistrarArquivoUseCase, args: Args) -> None:
    """Loop continuo que varre o inbox a cada `intervalo_segundos`."""
    while True:
        try:
            await executar_uma_varredura(caso, args)
        except Exception:
            logger.exception("erro na varredura do inbox")
        await asyncio.sleep(args.intervalo_segundos)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv if argv is not None else sys.argv[1:])

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s - %(message)s",
    )

    from core.container import construir_container

    from core.config import obter_configuracoes

    config = obter_configuracoes()
    container = construir_container(config)
    asyncio.run(executar_loop(container.registrar_arquivo, args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
