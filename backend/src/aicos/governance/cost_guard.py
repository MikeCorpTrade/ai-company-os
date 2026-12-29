"""Garde de coût (ADR-0007) : aucune dépense possible par défaut."""

from enum import StrEnum

# Constante et non réglage : ni variable d'environnement, ni route, ni agent ne peut l'activer.
# La politique en base, modifiable par le CEO seul, viendra avec le routeur LLM (TS-032).
PAID_PROVIDERS = False


class CostClass(StrEnum):
    FREE = "free"
    PAID = "paid"


def cost_allowed(*classes: CostClass) -> bool:
    """Vrai si tout est gratuit : une seule classe payante suffit à refuser."""
    return PAID_PROVIDERS or all(item == CostClass.FREE for item in classes)
