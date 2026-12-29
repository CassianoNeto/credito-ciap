"""Ponto de entrada do processing-worker.

O worker nao e um servico HTTP de dados: ele consome jobs da fila, processa
**uma empresa por vez** (lock por CNPJ), persiste o status e publica o
progresso. O unico endpoint HTTP e o de saude, usado pelo `docker compose`.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress

import uvicorn

from core.config import obter_configuracoes
from core.container import Container, construir_container
from core.logging_config import configurar_logging
from interfaces.http.health import criar_app_saude
from interfaces.workers.consumer import ConsumerProcessamento

logger = logging.getLogger(__name__)


async def main() -> None:
    """Sobe o servidor de saude e o consumer da fila."""
    config = obter_configuracoes()
    configurar_logging(config.log_nivel, config.log_formato_json)

    container = construir_container(config)
    consumer = ConsumerProcessamento(
        container.fila,
        container.processar_empresa,
        concorrencia=config.worker_concorrencia,
        tentativas_maximas=config.tentativas_maximas,
        espera_segundos=config.espera_consumo_segundos,
    )
    servidor = uvicorn.Server(
        uvicorn.Config(
            criar_app_saude(config, container),
            host="0.0.0.0",  # noqa: S104
            port=config.porta_saude,
            log_level="warning",
        )
    )

    tarefa_saude = asyncio.create_task(servidor.serve())
    tarefa_consumer = asyncio.create_task(consumer.executar())
    logger.info(
        "worker iniciado",
        extra={
            "servico": config.servico,
            "ambiente": config.ambiente,
            "concorrencia": config.worker_concorrencia,
        },
    )

    try:
        await asyncio.gather(tarefa_saude, tarefa_consumer)
    except (asyncio.CancelledError, KeyboardInterrupt):
        logger.info("worker encerrando", extra={"servico": config.servico})
    finally:
        servidor.should_exit = True
        tarefa_consumer.cancel()
        with suppress(asyncio.CancelledError):
            await tarefa_consumer
        await _encerrar(container)


async def _encerrar(container: Container) -> None:
    """Libera os recursos do container."""
    await container.encerrar()
    logger.info("worker encerrado")


if __name__ == "__main__":
    asyncio.run(main())
