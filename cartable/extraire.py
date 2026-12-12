"""Texte d'un cours, page par page (PDF), diapo par diapo (PPTX) ou d'un bloc (DOCX, TXT, MD)."""
from pathlib import Path


def pages_de(source):
    """Liste des textes, une entrée par page ou diapo. None si le format n'a pas de texte lisible (image…)."""
    source = Path(source)
    ext = source.suffix.lower()
    if ext == ".pdf":
        import pymupdf
        with pymupdf.open(source) as d:
            return [p.get_text() for p in d]
    if ext == ".pptx":
        import pptx
        return ["\n".join([sh.text_frame.text for sh in s.shapes if sh.has_text_frame]
                          + [" | ".join(c.text for c in row.cells) for sh in s.shapes if sh.has_table for row in sh.table.rows]
                          + ([f"[notes] {s.notes_slide.notes_text_frame.text}"] if s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip() else []))
                for s in pptx.Presentation(source).slides]
    if ext == ".docx":
        import docx
        return ["\n".join(p.text for p in docx.Document(source).paragraphs)]
    if ext in (".txt", ".md"):
        return [source.read_text(encoding="utf-8", errors="replace")]
    return None


def unite(source):
    return "diapo" if Path(source).suffix.lower() == ".pptx" else "p."


def afficher(source, maxi, pages=None):
    """Texte prêt à lire par Claude, coupé à `maxi` caractères pour ménager le quota."""
    tout = pages_de(source)
    if tout is None:
        return f"Format sans texte ({Path(source).suffix}) : regarde le fichier en image."
    debut, fin = (int(x) for x in pages.split("-")) if pages else (1, len(tout))
    sortie, total = [], 0
    for i, t in enumerate(tout, 1):
        if not debut <= i <= fin:
            continue
        t = t.strip()
        marque = "  SCAN : peu ou pas de texte, à lire en image" if len(t) < 40 else ""
        if total + len(t) > maxi:
            sortie.append(f"===== COUPÉ avant {unite(source)} {i} sur {len(tout)} : relance avec --pages {i}-{fin} =====")
            break
        total += len(t)
        sortie.append(f"===== {unite(source)} {i}{marque} =====\n{t}\n")
    return "\n".join(sortie)
