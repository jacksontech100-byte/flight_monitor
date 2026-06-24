from app.models.base import Base
from app.models.rota import RotaMonitorada
from app.models.passagem import Passagem
from app.models.usuario import Usuario
from app.models.agendamento import Agendamento
from app.models.destino import DestinoMonitorado
from app.models.hotel import OfertaHotel
from app.models.oportunidade import Oportunidade
from app.models.configuracao import (
    ConfigAgente,
    ConfigLLM,
    ConfigPrompt,
    ConfigTool,
    ConfigWorkflow,
)

__all__ = [
    "Base",
    "RotaMonitorada",
    "Passagem",
    "Usuario",
    "Agendamento",
    "DestinoMonitorado",
    "OfertaHotel",
    "Oportunidade",
    "ConfigLLM",
    "ConfigPrompt",
    "ConfigTool",
    "ConfigAgente",
    "ConfigWorkflow",
]
