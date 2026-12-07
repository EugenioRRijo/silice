"""PDF ficticio de N paginas con solo un rotulo (reportlab, extra `informes`), compartido por las
pruebas del PDF de la empresa y las de la fusion."""

from __future__ import annotations

import io

from reportlab.pdfgen import canvas


def paginas_en_blanco(n: int, **opciones: object) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, **opciones)
    for i in range(n):
        c.drawString(40, 700, f"Hoja {i + 1}")
        c.showPage()
    c.save()
    return buf.getvalue()
