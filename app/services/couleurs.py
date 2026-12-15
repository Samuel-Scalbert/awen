"""Les couleurs d'Awen : la palette d'origine et dix ambiances au choix.

Seules les couleurs changent ; mise en page, polices et contenu restent ceux
d'Awen. Chaque palette redéfinit les variables de style.css (fond, cartes,
texte, accent...) ; la page les reçoit dans un <style> écrit par base.html.
Le choix vit dans un cookie, propre à chaque appareil.

Les dix ambiances viennent du labo de thèmes du 15/12/2026 (docs/themes.md) :
six palettes d'éditeurs de code parmi les plus téléchargées, quatre
esthétiques nées sur les réseaux.
"""
from markupsafe import Markup

COOKIE = "awen_couleurs"
DEFAUT = "origine"


def _rgba(hexa, alpha):
    h = hexa.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    # Écrit comme dans style.css : « .12 », pas « 0.12 ».
    return f"rgba({r}, {g}, {b}, {alpha:g})".replace(" 0.", " .")


def _palette(nom, famille, vibe, schema, **c):
    """c : les couleurs de base ; les teintes douces en dérivent."""
    clair = schema == "clair"
    c.setdefault("accent_soft", _rgba(c["accent"], .14 if clair else .12))
    c.setdefault("accent_ring", _rgba(c["accent"], .45 if clair else .38))
    c.setdefault("danger_soft", _rgba(c["danger"], .12 if clair else .14))
    variables = {"--" + k.replace("_", "-"): v for k, v in c.items()}
    return {"nom": nom, "famille": famille, "vibe": vibe, "schema": schema,
            "variables": variables}


PALETTES = {
    "origine": _palette(
        "Origine", "Awen", "Nuit bleutée et menthe : l'Awen de toujours.", "sombre",
        bg="#0f1115", card="#1a1e26", bg_sunken="#12151c", card_hover="#212734",
        border="#262c38", border_strong="#333c4d", text="#e6e6e6",
        muted="#8b93a3", muted_strong="#a8b0bf", accent="#6ee7b7",
        on_accent="#0b1f17", danger="#e2706d", warn="#d7b45a", info="#7cc6f0"),
    "catppuccin": _palette(
        "Catppuccin", "palette", "Pastels doux sur un fond sombre velouté.", "sombre",
        bg="#1e1e2e", card="#28283c", bg_sunken="#181825", card_hover="#313244",
        border="#363749", border_strong="#45475a", text="#cdd6f4",
        muted="#9399b2", muted_strong="#bac2de", accent="#cba6f7",
        on_accent="#1e1e2e", danger="#f38ba8", warn="#f9e2af", info="#89b4fa"),
    "dracula": _palette(
        "Dracula", "palette", "Nuit violette et néons rose et vert.", "sombre",
        bg="#21222c", card="#282a36", bg_sunken="#191a21", card_hover="#343746",
        border="#383a4a", border_strong="#4d5066", text="#f8f8f2",
        muted="#9aa0b8", muted_strong="#d2d5e4", accent="#bd93f9",
        on_accent="#191a21", danger="#ff5555", warn="#f1fa8c", info="#8be9fd"),
    "nord": _palette(
        "Nord", "palette", "Arctique : gris-bleu, givre, calme scandinave.", "sombre",
        bg="#2e3440", card="#3b4252", bg_sunken="#292e39", card_hover="#434c5e",
        border="#434c5e", border_strong="#4c566a", text="#eceff4",
        muted="#a5aebe", muted_strong="#d8dee9", accent="#88c0d0",
        on_accent="#2e3440", danger="#e08a92", warn="#ebcb8b", info="#81a1c1"),
    "tokyo-night": _palette(
        "Tokyo Night", "palette", "Les néons de Tokyo la nuit, bleu et violet.", "sombre",
        bg="#1a1b26", card="#24283b", bg_sunken="#16161e", card_hover="#292e42",
        border="#2f3549", border_strong="#414868", text="#c0caf5",
        muted="#8a92bd", muted_strong="#a9b1d6", accent="#7aa2f7",
        on_accent="#16161e", danger="#f7768e", warn="#e0af68", info="#7dcfff"),
    "gruvbox": _palette(
        "Gruvbox", "palette", "Rétro chaud, comme un salon des années 70.", "sombre",
        bg="#282828", card="#32302f", bg_sunken="#1d2021", card_hover="#3c3836",
        border="#3c3836", border_strong="#504945", text="#ebdbb2",
        muted="#a89984", muted_strong="#d5c4a1", accent="#fabd2f",
        on_accent="#282828", danger="#fb4934", warn="#fe8019", info="#83a598"),
    "rose-pine": _palette(
        "Rosé Pine", "palette", "Rose fané et vert sapin, élégant sans briller.", "sombre",
        bg="#191724", card="#1f1d2e", bg_sunken="#16141f", card_hover="#26233a",
        border="#2e2b40", border_strong="#403d52", text="#e0def4",
        muted="#908caa", muted_strong="#b9b6d0", accent="#ebbcba",
        on_accent="#191724", danger="#eb6f92", warn="#f6c177", info="#9ccfd8"),
    "dark-academia": _palette(
        "Dark academia", "esthétique",
        "Vieille bibliothèque : bois, cuir, parchemin, bougie.", "sombre",
        bg="#1f1a17", card="#2a231f", bg_sunken="#191411", card_hover="#342b26",
        border="#3b2f2a", border_strong="#574537", text="#e4dccb",
        muted="#a8977f", muted_strong="#cfc3ab", accent="#c9a35f",
        on_accent="#1f1a17", danger="#d0675f", warn="#d9a74a", info="#8fa7b3"),
    "cottagecore": _palette(
        "Cottagecore", "esthétique", "La campagne : lin, sauge, fleurs séchées.", "clair",
        bg="#f3eee2", card="#fbf8f1", bg_sunken="#ece5d6", card_hover="#f4efe4",
        border="#e2d9c6", border_strong="#cbbfa6", text="#3d2e24",
        muted="#7a6a5c", muted_strong="#5a4a3e", accent="#5f7339",
        on_accent="#fbf8f1", danger="#a8473b", warn="#94650e", info="#4f6f8a"),
    "synthwave": _palette(
        "Synthwave", "esthétique",
        "Coucher de soleil néon des années 80, rose et cyan.", "sombre",
        bg="#1a0f2e", card="#241640", bg_sunken="#140b24", card_hover="#2d1b4e",
        border="#34215a", border_strong="#4a3278", text="#e8f6ff",
        muted="#a99cc9", muted_strong="#cfc6ea", accent="#ff4f8b",
        on_accent="#1a0f2e", danger="#ff6b6b", warn="#ffb347", info="#05d9e8"),
    "japandi": _palette(
        "Japandi", "esthétique", "Japon et Scandinavie : bois clair, pierre, sobriété.",
        "clair",
        bg="#ecebe7", card="#f7f6f3", bg_sunken="#e3e1db", card_hover="#efeeea",
        border="#dcd8ce", border_strong="#c5c0b3", text="#1f1f1d",
        muted="#6b6862", muted_strong="#3a3a36", accent="#5f6b5c",
        on_accent="#f7f6f3", danger="#a4483a", warn="#86621a", info="#4b6a80"),
}


def courante(request):
    """La palette choisie sur cet appareil, celle d'origine sinon."""
    cle = request.cookies.get(COOKIE, DEFAUT)
    return cle if cle in PALETTES else DEFAUT


def style(cle):
    """Le bloc <style> qui pose les couleurs d'une palette ; vide pour
    l'origine, que style.css porte déjà."""
    if cle == DEFAUT or cle not in PALETTES:
        return Markup("")
    lignes = "".join(f"{k}:{v};" for k, v in PALETTES[cle]["variables"].items())
    return Markup(f"<style>:root{{{lignes}}}</style>")
