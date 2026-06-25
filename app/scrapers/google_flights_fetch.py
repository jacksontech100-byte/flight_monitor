"""Fetcher customizado da `fast-flights` que contorna o consentimento do Google.

Em VMs com IP na União Europeia, o Google intercepta a requisição de voos e
responde com a página de consentimento de cookies (``consent.google.com``,
``gl=DE`` etc.) em vez da página de resultados. A `fast-flights` então não
encontra o ``<script>`` com os dados e quebra em ``script.text()``
(``AttributeError: 'NoneType' object has no attribute 'text'``).

A solução é mandar o cookie de consentimento já "aceito" do Google: aí ele
serve a página de voos direto, mesmo a partir de um IP da UE. Plugamos isso via
o mecanismo de ``FetchIntegration`` da `fast-flights`.
"""

from __future__ import annotations

import logging

from fast_flights.integrations.base import FetchIntegration
from fast_flights.querying import Query
from primp import Client

logger = logging.getLogger(__name__)

_GOOGLE_FLIGHTS_URL = "https://www.google.com/travel/flights"

# Cookies de consentimento (GDPR) já aceito. `SOCS` é o cookie moderno; mantemos
# `CONSENT=YES+` para compatibilidade com o fluxo antigo de consentimento.
_CONSENT_COOKIES = {
    "CONSENT": "YES+",
    "SOCS": "CAESEwgDEgk0ODE3Nzk3MjQaAmVuIAEaBgiA_LyaBg",
}


class ConsentFetch(FetchIntegration):
    """Replica o fetcher padrão da `fast-flights`, mas injeta o cookie de
    consentimento do Google antes de buscar a página de voos."""

    def __init__(self, proxy: str | None = None) -> None:
        self._proxy = proxy

    def _client(self) -> Client:
        kwargs = {"referer": True, "proxy": self._proxy, "cookie_store": True}
        try:
            # Mesmo perfil de impersonação usado pela fast-flights por padrão.
            return Client(impersonate="chrome_145", impersonate_os="macos", **kwargs)
        except Exception:  # primp sem esse perfil: usa o cliente padrão.
            return Client(**kwargs)

    def fetch_html(self, q: Query | str, /) -> str:
        client = self._client()
        client.set_cookies("https://www.google.com", _CONSENT_COOKIES)
        params = q.params() if isinstance(q, Query) else {"q": q}
        return client.get(_GOOGLE_FLIGHTS_URL, params=params).text
