"""Génération d'UUID v7 (RFC 9562) : ni Python 3.13 ni PostgreSQL 17 ne la fournissent."""

import secrets
import time
from uuid import UUID


def uuid7() -> UUID:
    """UUID v7 : 48 bits d'horodatage Unix (ms), version, variante et 74 bits aléatoires.

    Croissant d'une milliseconde à l'autre ; l'ordre au sein d'une même milliseconde est aléatoire.
    """
    timestamp_ms = time.time_ns() // 1_000_000
    value = (timestamp_ms & 0xFFFF_FFFF_FFFF) << 80
    value |= 0x7 << 76  # version
    value |= secrets.randbits(12) << 64  # rand_a
    value |= 0b10 << 62  # variante
    value |= secrets.randbits(62)  # rand_b
    return UUID(int=value)
