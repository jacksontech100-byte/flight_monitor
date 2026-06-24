"""Serviço de busca de locais (aeroportos e cidades) para autocomplete.

Fonte primária: a API gratuita de autocomplete da **TravelPayouts**
(`autocomplete.travelpayouts.com/places2`) — sem chave, com nomes em PT-BR.
Fallback: uma lista local de aeroportos/cidades do Brasil, usada quando a API
está indisponível.
"""

from __future__ import annotations

import logging
import unicodedata

import httpx

logger = logging.getLogger(__name__)

_API_URL = "https://autocomplete.travelpayouts.com/places2"
_TIMEOUT = 6.0

# ── Fallback local: principais aeroportos do Brasil ─────────────────
AEROPORTOS_BR: list[dict] = [
    {"code": "GRU", "nome": "Guarulhos", "cidade": "São Paulo"},
    {"code": "CGH", "nome": "Congonhas", "cidade": "São Paulo"},
    {"code": "VCP", "nome": "Viracopos", "cidade": "Campinas"},
    {"code": "GIG", "nome": "Galeão", "cidade": "Rio de Janeiro"},
    {"code": "SDU", "nome": "Santos Dumont", "cidade": "Rio de Janeiro"},
    {"code": "BSB", "nome": "Juscelino Kubitschek", "cidade": "Brasília"},
    {"code": "CNF", "nome": "Confins", "cidade": "Belo Horizonte"},
    {"code": "SSA", "nome": "Luís Eduardo Magalhães", "cidade": "Salvador"},
    {"code": "REC", "nome": "Guararapes", "cidade": "Recife"},
    {"code": "FOR", "nome": "Pinto Martins", "cidade": "Fortaleza"},
    {"code": "POA", "nome": "Salgado Filho", "cidade": "Porto Alegre"},
    {"code": "CWB", "nome": "Afonso Pena", "cidade": "Curitiba"},
    {"code": "FLN", "nome": "Hercílio Luz", "cidade": "Florianópolis"},
    {"code": "MAO", "nome": "Eduardo Gomes", "cidade": "Manaus"},
    {"code": "BEL", "nome": "Val de Cans", "cidade": "Belém"},
    {"code": "NAT", "nome": "Aluízio Alves", "cidade": "Natal"},
    {"code": "MCZ", "nome": "Zumbi dos Palmares", "cidade": "Maceió"},
    {"code": "VIX", "nome": "Eurico de Aguiar Salles", "cidade": "Vitória"},
    {"code": "GYN", "nome": "Santa Genoveva", "cidade": "Goiânia"},
    {"code": "CGB", "nome": "Marechal Rondon", "cidade": "Cuiabá"},
    {"code": "CGR", "nome": "Campo Grande", "cidade": "Campo Grande"},
    {"code": "SLZ", "nome": "Cunha Machado", "cidade": "São Luís"},
    {"code": "JPA", "nome": "Castro Pinto", "cidade": "João Pessoa"},
    {"code": "AJU", "nome": "Santa Maria", "cidade": "Aracaju"},
    {"code": "THE", "nome": "Senador Petrônio Portella", "cidade": "Teresina"},
    {"code": "PMW", "nome": "Brigadeiro Lysias Rodrigues", "cidade": "Palmas"},
    {"code": "PVH", "nome": "Jorge Teixeira", "cidade": "Porto Velho"},
    {"code": "RBR", "nome": "Plácido de Castro", "cidade": "Rio Branco"},
    {"code": "BVB", "nome": "Atlas Brasil Cantanhede", "cidade": "Boa Vista"},
    {"code": "MCP", "nome": "Alberto Alcolumbre", "cidade": "Macapá"},
    {"code": "IGU", "nome": "Cataratas", "cidade": "Foz do Iguaçu"},
    {"code": "NVT", "nome": "Ministro Victor Konder", "cidade": "Navegantes"},
    {"code": "LDB", "nome": "Governador José Richa", "cidade": "Londrina"},
    {"code": "UDI", "nome": "Ten. Cel. Av. César Bombonato", "cidade": "Uberlândia"},
    {"code": "RAO", "nome": "Leite Lopes", "cidade": "Ribeirão Preto"},
    {"code": "JOI", "nome": "Lauro Carneiro de Loyola", "cidade": "Joinville"},
    {"code": "IOS", "nome": "Jorge Amado", "cidade": "Ilhéus"},
    {"code": "BPS", "nome": "Porto Seguro", "cidade": "Porto Seguro"},
    {"code": "FEN", "nome": "Fernando de Noronha", "cidade": "Fernando de Noronha"},
    {"code": "MGF", "nome": "Sílvio Name Júnior", "cidade": "Maringá"},
]

# ── Fallback local: cidades (aeroportos + destinos turísticos) ──────
_CIDADES_EXTRAS = [
    "Gramado", "Canela", "Búzios", "Paraty", "Campos do Jordão", "Bonito",
    "Jericoacoara", "Arraial do Cabo", "Caldas Novas", "Olinda",
    "Morro de São Paulo", "Ubatuba", "Balneário Camboriú", "Gramado",
    "Pipa", "Lençóis", "Tiradentes", "Petrópolis",
]
CIDADES_BR: list[dict] = [
    {"code": "", "nome": nome, "cidade": nome}
    for nome in dict.fromkeys(
        [a["cidade"] for a in AEROPORTOS_BR] + _CIDADES_EXTRAS
    )
]


def _normalizar(texto: str) -> str:
    """Minúsculas sem acento, para comparação tolerante."""
    base = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in base if not unicodedata.combining(c))


async def _buscar_api(termo: str, tipo: str, limite: int) -> list[dict]:
    """Consulta a API de autocomplete da TravelPayouts."""
    params = [("term", termo), ("locale", "pt"), ("types[]", tipo)]
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(_API_URL, params=params)
            resp.raise_for_status()
            dados = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Autocomplete TravelPayouts indisponível: %s", exc)
        return []

    saida: list[dict] = []
    for item in dados if isinstance(dados, list) else []:
        if item.get("type") != tipo:
            continue
        saida.append({
            "code": item.get("code") or "",
            "nome": item.get("name") or "",
            "cidade": item.get("city_name") or item.get("name") or "",
            "pais": item.get("country_name") or "",
            "tipo": tipo,
        })
        if len(saida) >= limite:
            break
    return saida


def _buscar_local(termo: str, tipo: str, limite: int) -> list[dict]:
    """Filtra a lista local de aeroportos/cidades do Brasil."""
    base = AEROPORTOS_BR if tipo == "airport" else CIDADES_BR
    alvo = _normalizar(termo)
    achados: list[dict] = []
    for loc in base:
        texto = _normalizar(f"{loc.get('code', '')} {loc['nome']} {loc['cidade']}")
        if alvo in texto:
            achados.append({**loc, "pais": "Brasil", "tipo": tipo})
        if len(achados) >= limite:
            break
    return achados


async def buscar_locais(termo: str, tipo: str = "airport", limite: int = 8) -> list[dict]:
    """Busca locais para autocomplete.

    `tipo`: ``airport`` (aeroportos) ou ``city`` (cidades).
    Tenta a API gratuita; se falhar ou não retornar nada, usa a lista local.
    """
    termo = (termo or "").strip()
    if len(termo) < 2:
        return []

    tipo = tipo if tipo in ("airport", "city") else "airport"
    resultados = await _buscar_api(termo, tipo, limite)
    if resultados:
        return resultados

    logger.info("Usando fallback local para autocomplete de '%s' (%s).", termo, tipo)
    return _buscar_local(termo, tipo, limite)
