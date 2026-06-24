"""Endpoints de autocomplete de locais (aeroportos e cidades)."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.services import locais_service

router = APIRouter()


@router.get("/aeroportos", summary="Autocomplete de aeroportos")
async def aeroportos(q: str = Query(..., min_length=2, max_length=60, description="Termo de busca")):
    """Busca aeroportos por nome, cidade ou código IATA."""
    return await locais_service.buscar_locais(q, tipo="airport")


@router.get("/cidades", summary="Autocomplete de cidades")
async def cidades(q: str = Query(..., min_length=2, max_length=60, description="Termo de busca")):
    """Busca cidades por nome."""
    return await locais_service.buscar_locais(q, tipo="city")
