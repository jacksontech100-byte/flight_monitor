"""Registro de tools disponíveis para os agentes.

As tools são funções Python definidas no código — o painel administrativo
apenas **liga/desliga e parametriza** o que já está registrado aqui (não é
possível, nem seguro, escrever código de tool por um painel web).

Para adicionar uma tool nova: implemente a função (ex.: em `viagem.py`) e
registre-a em `TOOLS_REGISTRO`.
"""

from __future__ import annotations

from typing import Callable

from app.agent.tools.viagem import cotacao_dolar, dias_ate, feriados_nacionais

# nome → metadados da tool. O `nome` é a chave usada pela ConfigTool/ConfigAgente.
TOOLS_REGISTRO: dict[str, dict] = {
    "cotacao_dolar": {
        "func": cotacao_dolar,
        "descricao": "Consulta a cotação atual do dólar (USD-BRL).",
    },
    "feriados_nacionais": {
        "func": feriados_nacionais,
        "descricao": "Lista os feriados nacionais do Brasil de um ano.",
    },
    "dias_ate": {
        "func": dias_ate,
        "descricao": "Calcula quantos dias faltam até uma data (AAAA-MM-DD).",
    },
}


def nomes_registrados() -> list[str]:
    """Nomes de todas as tools disponíveis no registro."""
    return list(TOOLS_REGISTRO.keys())


def listar_tools() -> list[dict]:
    """Metadados das tools registradas (nome + descrição)."""
    return [
        {"nome": nome, "descricao": meta["descricao"]}
        for nome, meta in TOOLS_REGISTRO.items()
    ]


def tools_por_nomes(nomes: list[str]) -> list[Callable]:
    """Resolve uma lista de nomes para as funções de tool correspondentes.

    Nomes desconhecidos são ignorados (a tool pode ter sido removida do código).
    """
    funcs: list[Callable] = []
    for nome in nomes or []:
        meta = TOOLS_REGISTRO.get(nome)
        if meta:
            funcs.append(meta["func"])
    return funcs
