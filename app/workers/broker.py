"""Configuração do broker Taskiq com Redis."""

from __future__ import annotations

import asyncio
import logging
from typing import AsyncGenerator

from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError
from taskiq_redis import ListQueueBroker, RedisAsyncResultBackend

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()


class ResilientListQueueBroker(ListQueueBroker):
    """ListQueueBroker que não derruba o worker em timeouts de leitura.

    O ``listen()`` original do taskiq-redis só trata ``ConnectionError``. Um
    ``BRPOP`` bloqueante, numa fila ociosa, pode estourar o timeout de leitura
    do socket (ou ter a conexão TCP ociosa derrubada por NAT/firewall) e o
    redis-py levanta ``TimeoutError`` — que NÃO é subclasse de
    ``ConnectionError`` — derrubando o loop de escuta mesmo com o Redis saudável.
    Aqui tratamos ambos e apenas reconectamos. ``BRPOP`` só remove um item
    quando há dado pra retornar, então retentar não perde mensagens.
    """

    async def listen(self) -> AsyncGenerator[bytes, None]:
        redis_brpop_data_position = 1
        while True:
            try:
                async with Redis(connection_pool=self.connection_pool) as redis_conn:
                    yield (await redis_conn.brpop(self.queue_name))[
                        redis_brpop_data_position
                    ]
            except (
                RedisConnectionError,
                RedisTimeoutError,
                asyncio.TimeoutError,
            ) as exc:
                logger.warning(
                    "Redis indisponível ao escutar a fila, reconectando: %s", exc
                )
                await asyncio.sleep(1)
                continue


# Broker: usa Redis como fila de tarefas
result_backend = RedisAsyncResultBackend(redis_url=settings.REDIS_URL)

broker = ResilientListQueueBroker(
    url=settings.REDIS_URL,
    # Mantém a conexão viva durante BRPOPs ociosos longos (evita o socket ser
    # derrubado por NAT/firewall) e revalida a conexão periodicamente.
    socket_keepalive=True,
    health_check_interval=30,
).with_result_backend(result_backend)
