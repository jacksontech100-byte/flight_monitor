from fastapi import APIRouter

from app.api.rotas import router as rotas_router
from app.api.passagens import router as passagens_router
from app.api.usuarios import router as usuarios_router
from app.api.webhooks import router as webhooks_router
from app.api.auth import router as auth_router
from app.api.agendamentos import router as agendamentos_router
from app.api.destinos import router as destinos_router
from app.api.hoteis import router as hoteis_router
from app.api.oportunidades import router as oportunidades_router
from app.api.locais import router as locais_router
from app.api.config import router as config_router

api_router = APIRouter()
api_router.include_router(rotas_router, prefix="/rotas", tags=["Rotas Monitoradas"])
api_router.include_router(passagens_router, prefix="/passagens", tags=["Passagens"])
api_router.include_router(usuarios_router, prefix="/usuarios", tags=["Usuários"])
api_router.include_router(webhooks_router, prefix="/webhooks", tags=["Webhooks"])
api_router.include_router(auth_router, prefix="/auth", tags=["Autenticação"])
api_router.include_router(agendamentos_router, prefix="/agendamentos", tags=["Agendamentos"])
api_router.include_router(destinos_router, prefix="/destinos", tags=["Destinos de Hotel"])
api_router.include_router(hoteis_router, prefix="/hoteis", tags=["Hotéis"])
api_router.include_router(oportunidades_router, prefix="/oportunidades", tags=["Oportunidades"])
api_router.include_router(locais_router, prefix="/locais", tags=["Locais"])
api_router.include_router(config_router, prefix="/config", tags=["Configuração"])
