"""Worker cloth labels for both the high-resolution print and four VAT tiers."""


def civic(name, bone):
    if not name.startswith("Sun / "):
        return name
    return ("Head • " if bone == "head" else "Lower | " + bone + " | ") + name
