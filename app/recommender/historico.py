from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Interacao:
    """Um filme do histórico do usuário: assistido, avaliado ou ambos."""

    filme_id: int
    nota: int | None  # None = assistiu, mas não avaliou
