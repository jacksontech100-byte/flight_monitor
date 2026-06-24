from app.schemas.rota import RotaCreate, RotaUpdate, RotaOut
from app.schemas.passagem import PassagemOut, PassagemFiltro
from app.schemas.usuario import UsuarioCreate, UsuarioUpdate, UsuarioOut
from app.schemas.webhook import TelegramUpdate, WhatsAppMessage

__all__ = [
    "RotaCreate", "RotaUpdate", "RotaOut",
    "PassagemOut", "PassagemFiltro",
    "UsuarioCreate", "UsuarioUpdate", "UsuarioOut",
    "TelegramUpdate", "WhatsAppMessage",
]
