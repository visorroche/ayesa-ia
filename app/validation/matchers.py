from rapidfuzz import fuzz

PALAVRAS_ACEITE = ["sim", "aceito", "concordo", "autorizo", "confirmo", "afirmo"]


def _normalizar(valor) -> str:
    return str(valor).strip().lower() if valor is not None else ""


def exact_match(extraido: str | None, referencia: str | None) -> float:
    """1.0 se igual (case-insensitive, strip), 0.0 caso contrário."""
    if not extraido or not referencia:
        return 0.0
    return 1.0 if _normalizar(extraido) == _normalizar(referencia) else 0.0


def fuzzy_match(extraido: str | None, referencia: str | None) -> float:
    """Token sort ratio via rapidfuzz, normalizado 0.0-1.0."""
    if not extraido or not referencia:
        return 0.0
    return fuzz.token_sort_ratio(_normalizar(extraido), _normalizar(referencia)) / 100.0


def cpf_match(extraido: str | None, referencia: str | None) -> float:
    """1.0 se os 3 primeiros dígitos coincidem, 0.0 caso contrário."""
    if not extraido or not referencia:
        return 0.0
    d1 = "".join(c for c in str(extraido) if c.isdigit())
    d2 = "".join(c for c in str(referencia) if c.isdigit())
    if len(d1) < 3 or len(d2) < 3:
        return 0.0
    return 1.0 if d1[:3] == d2[:3] else 0.0


def aceite_match(texto: str | None) -> float:
    """1.0 se o texto contém aceite verbal expresso, 0.0 caso contrário."""
    if not texto:
        return 0.0
    texto_normalizado = _normalizar(texto)
    return 1.0 if any(p in texto_normalizado for p in PALAVRAS_ACEITE) else 0.0


def nome_match(extraido: str | None, referencia: str | None) -> float:
    """
    Lógica especial para nomes:
    - 1.0 se prenome igual (case-insensitive)
    - 0.8 se prenome igual e sobrenome parcialmente diferente
    - 0.0 se prenome diferente ou algum lado vazio
    """
    if not extraido or not referencia:
        return 0.0

    prenome_extraido, *resto_extraido = _normalizar(extraido).split(" ", 1)
    prenome_referencia, *resto_referencia = _normalizar(referencia).split(" ", 1)

    if prenome_extraido != prenome_referencia:
        return 0.0

    sobrenome_extraido = resto_extraido[0] if resto_extraido else ""
    sobrenome_referencia = resto_referencia[0] if resto_referencia else ""

    if not sobrenome_extraido and not sobrenome_referencia:
        return 1.0
    if sobrenome_extraido == sobrenome_referencia:
        return 1.0
    if fuzzy_match(sobrenome_extraido, sobrenome_referencia) >= 0.5:
        return 0.8
    return 0.8 if sobrenome_extraido or sobrenome_referencia else 1.0
