import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_los_colores_y_la_fuente_viven_solo_en_el_tema():
    for name in ("style.css", "app.js", "index.html"):
        text = (SITE / name).read_text(encoding="utf-8")
        assert not re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(|system-ui|sans-serif", text), name


def test_toda_variable_usada_existe_en_el_tema():
    theme = (SITE / "tema.css").read_text(encoding="utf-8")
    defined = set(re.findall(r"(--[\w-]+)\s*:", theme))
    used = set()
    for name in ("style.css", "app.js"):
        used |= set(re.findall(r"var\((--[\w-]+)\)", (SITE / name).read_text(encoding="utf-8")))
    assert used <= defined, used - defined
