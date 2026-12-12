def escape_text(text: str) -> str:
    flat = text.replace("\r", " ").replace("\n", " ")
    return flat.replace("<", "&lt;").replace(">", "&gt;")
