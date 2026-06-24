"""Configuração do broker Taskiq com Redis."""

from __future__ import annotations

from taskiq_redis import ListQueueBroker, RedisAsyncResultBackend

from app.config import get_settings

settings = get_settings()

# Broker: usa Redis como fila de tarefas
result_backend = RedisAsyncResultBackend(redis_url=settings.REDIS_URL)

broker = ListQueueBroker(url=settings.REDIS_URL).with_result_backend(result_backend)
