"""Genera los PDF de docs/ a partir de todos sus Markdown (también los de docs/paneles/).

Uso (desde la raíz del repositorio):
    pip install markdown fpdf2
    python docs/generar_pdfs.py

Tipografía: DejaVu Sans (paquete `fonts-dejavu-core` en Linux / Streamlit Cloud, o instalada en Windows) y, si no
está, Arial. Antes de escribir cada PDF se verifica que la fuente tenga todos los caracteres del documento (tildes,
eñes, símbolos y el árbol de carpetas); si falta alguno, el script se detiene e indica cuál.
"""
from __future__ import annotations

import re
import sys
from html import unescape
from pathlib import Path

import markdown
from fpdf import FPDF
from fpdf.fonts import FontFace, TextStyle

DOCS = Path(__file__).resolve().parent
RAIZ = DOCS.parent
LOGO = RAIZ / "static" / "icon-192.png"
# Paleta base de SIA: marino #142033, acero #2E5772, verde azulado #3F7C70
AZUL_NOCHE, AZUL, LILA = (20, 32, 51), (46, 87, 114), (63, 124, 112)
_LOCAL = Path.home() / "AppData/Local/Microsoft/Windows/Fonts"


def _dejavu(carpeta: str | Path) -> dict[str, str]:
    c = Path(carpeta)
    return {"regular": str(c / "DejaVuSans.ttf"), "B": str(c / "DejaVuSans-Bold.ttf"),
            "I": str(c / "DejaVuSans-Oblique.ttf"), "BI": str(c / "DejaVuSans-BoldOblique.ttf"),
            "mono": str(c / "DejaVuSansMono.ttf")}


# Orden de preferencia: DejaVu (Linux / Streamlit Cloud, Windows del sistema o del usuario) y luego Arial.
FUENTES = [
    _dejavu("/usr/share/fonts/truetype/dejavu"), _dejavu("C:/Windows/Fonts"), _dejavu(_LOCAL),
    {"regular": "C:/Windows/Fonts/arial.ttf", "B": "C:/Windows/Fonts/arialbd.ttf", "I": "C:/Windows/Fonts/ariali.ttf",
     "BI": "C:/Windows/Fonts/arialbi.ttf", "mono": "C:/Windows/Fonts/cour.ttf"},
]
_EMOJIS = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")


class Documento(FPDF):
    def __init__(self, titulo: str) -> None:
        super().__init__(format="A4")
        self.titulo = titulo
        self.fuente, self.mono, self.unicode = "Helvetica", "Courier", False
        self.juego: dict[str, str] | None = None
        for juego in FUENTES:
            if all(Path(p).exists() for p in juego.values()):
                self.add_font("SIA", "", juego["regular"])
                for estilo in ("B", "I", "BI"):
                    self.add_font("SIA", estilo, juego[estilo])
                for estilo in ("", "B", "I", "BI"):
                    self.add_font("SIAMono", estilo, juego["mono"])
                self.fuente, self.mono, self.unicode = "SIA", "SIAMono", True
                self.juego = juego
                break
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(16, 16, 16)
        self.set_title(titulo)
        self.set_author("Tech & Innovation Team")

    def header(self) -> None:
        self.set_fill_color(*AZUL_NOCHE)
        self.rect(0, 0, self.w, 22, style="F")
        self.set_fill_color(*LILA)
        self.rect(0, 22, self.w, 1.2, style="F")
        if LOGO.exists():
            self.image(str(LOGO), x=12, y=3, h=16)
        self.set_xy(31, 5)
        self.set_text_color(255, 255, 255)
        self.set_font(self.fuente, "B", 12)
        self.cell(0, 6, "SIA · Sistema de Asistencia Inteligente", new_x="LMARGIN", new_y="NEXT")
        self.set_x(31)
        self.set_font(self.fuente, "", 9)
        self.cell(0, 5, self.titulo)
        self.set_text_color(20, 32, 51)
        self.set_y(30)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font(self.fuente, "", 8)
        self.set_text_color(110, 120, 140)
        self.cell(0, 6, "SIA · Tech & Innovation Team · Institución inicial: IES N° 11", align="L")
        self.cell(0, 6, f"Página {self.page_no()}/{{nb}}", align="R")


def _preparar_html(texto: str, unicode_ok: bool) -> str:
    texto = _EMOJIS.sub("", texto)
    if not unicode_ok:  # fuentes base: solo latin-1
        for a, b in {"—": "-", "–": "-", "→": "->", "├": "+", "└": "+", "─": "-", "│": "|", "“": '"', "”": '"'}.items():
            texto = texto.replace(a, b)
    html = markdown.markdown(texto, extensions=["tables", "fenced_code"])
    html = re.sub(r"<hr\s*/?>", "", html)
    # fpdf2 no admite <code> en línea dentro de tablas: se muestra como texto común (los bloques <pre> se conservan)
    partes = re.split(r"(<pre>.*?</pre>)", html, flags=re.S)
    html = "".join(p if p.startswith("<pre>") else re.sub(r"</?code>", "", p) for p in partes)
    return html


def _faltantes(texto: str, ruta_fuente: str) -> set[str]:
    """Caracteres del texto que la fuente no puede dibujar (saltos de línea y espacios aparte)."""
    from fontTools.ttLib import TTFont

    cmap = TTFont(ruta_fuente, lazy=True).getBestCmap()
    return {c for c in set(texto) if not c.isspace() and ord(c) not in cmap}


def _verificar_glifos(pdf: Documento, html: str, nombre: str) -> None:
    if not pdf.juego:
        return
    bloques = re.findall(r"<pre>(.*?)</pre>", html, flags=re.S)
    resto = unescape(re.sub(r"<[^>]+>", "", re.sub(r"<pre>.*?</pre>", "", html, flags=re.S)))
    faltan = _faltantes(resto, pdf.juego["regular"]) | _faltantes(unescape("".join(bloques)), pdf.juego["mono"])
    if faltan:
        sys.exit(f"{nombre}: la fuente {Path(pdf.juego['regular']).name} no tiene estos caracteres: "
                 + " ".join(f"{c!r} (U+{ord(c):04X})" for c in sorted(faltan)))


def _texto_celda(html: str) -> str:
    """Texto plano de una celda (sin etiquetas, con entidades HTML resueltas)."""
    return unescape(re.sub(r"<[^>]+>", "", html)).strip()


def _tabla(pdf: Documento, html_tabla: str) -> None:
    """Dibuja una tabla con pdf.table(): estilos y anchos controlados (write_html arrastraba negritas)."""
    filas = [[_texto_celda(c) for c in re.findall(r"<t[dh](?:\s[^>]*)?>(.*?)</t[dh]>", fila, flags=re.S)]
             for fila in re.findall(r"<tr>(.*?)</tr>", html_tabla, flags=re.S)]
    filas = [f for f in filas if f]
    if not filas:
        return
    columnas = len(filas[0])
    anchos = {2: (28, 72), 3: (24, 38, 38)}.get(columnas)
    encabezado = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=AZUL)
    pdf.ln(1)
    pdf.set_font(pdf.fuente, size=9)
    with pdf.table(col_widths=anchos, headings_style=encabezado, line_height=5.2, text_align="LEFT",
                   cell_fill_color=(238, 240, 236), cell_fill_mode="ROWS", padding=1.6) as tabla:
        for fila in filas:
            renglon = tabla.row()
            for celda in fila + [""] * (columnas - len(fila)):
                renglon.cell(celda)
    pdf.ln(3)


def generar(md: Path, titulo: str) -> Path:
    pdf = Documento(titulo)
    pdf.alias_nb_pages()
    pdf.add_page()
    html = _preparar_html(md.read_text(encoding="utf-8"), pdf.unicode)
    _verificar_glifos(pdf, html, md.name)
    estilos = {
        "h1": TextStyle(font_family=pdf.fuente, font_style="B", font_size_pt=18, color=AZUL_NOCHE, t_margin=2, b_margin=4),
        "h2": TextStyle(font_family=pdf.fuente, font_style="B", font_size_pt=14, color=AZUL, t_margin=6, b_margin=2),
        "h3": TextStyle(font_family=pdf.fuente, font_style="B", font_size_pt=12, color=AZUL_NOCHE, t_margin=4, b_margin=1),
        "pre": TextStyle(font_family=pdf.mono, font_size_pt=7.5, color=(20, 32, 51)),
        "code": TextStyle(font_family=pdf.mono, font_size_pt=8.5),
    }
    for parte in re.split(r"(<table>.*?</table>)", html, flags=re.S):
        if parte.startswith("<table>"):
            _tabla(pdf, parte)
        elif parte.strip():
            pdf.set_font(pdf.fuente, size=10)
            pdf.write_html(parte, font_family=pdf.fuente, tag_styles=estilos)
    destino = md.with_suffix(".pdf")
    pdf.output(str(destino))
    return destino


def _titulo(md: Path) -> str:
    """Título del encabezado de página: el primer «# …» del documento, sin el sufijo « — SIA»."""
    for linea in md.read_text(encoding="utf-8").splitlines():
        if linea.startswith("# "):
            return re.sub(r"\s+[—-]\s+SIA$", "", linea[2:].strip())
    return md.stem.replace("_", " ").title()


def main() -> None:
    documentos = sorted(p for p in DOCS.rglob("*.md") if p.name.upper() != "README.MD")
    if not documentos:
        sys.exit(f"No hay documentos Markdown en {DOCS}")
    for ruta in documentos:
        destino = generar(ruta, _titulo(ruta))
        print(f"OK  {destino.relative_to(RAIZ).as_posix()}  ({destino.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
