"""Zapis liczb w zdaniach po polsku."""


def num(value: float, digits: int = 0) -> str:
    """Liczba po polsku, bez zbędnych zer i bez separatora tysięcy."""
    text = f"{round(value, digits):.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return ("0" if text == "-0" else text).replace(".", ",")


def signed(value: float, digits: int = 2) -> str:
    """Jak `num`, ze znakiem przy wartościach dodatnich."""
    text = num(value, digits)
    return text if text.startswith("-") or text == "0" else f"+{text}"
