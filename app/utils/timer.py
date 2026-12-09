from time import monotonic


def elapsed_ms(start: float) -> int:
    return round(1000 * (monotonic() - start))
