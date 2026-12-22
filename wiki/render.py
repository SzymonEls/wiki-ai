"""Strony PDF i obrazy w postaci, którą da się pokazać. Bez żadnej analizy treści."""

import io
import threading

import pypdfium2 as pdfium
from PIL import Image

from .store import WikiError

_lock = threading.Lock()  # pdfium nie jest bezpieczny wątkowo


def page_count(path):
    with _lock:
        try:
            document = pdfium.PdfDocument(path)
        except pdfium.PdfiumError as error:
            raise WikiError("Nie da się otworzyć tego PDF-a.", 422) from error
        try:
            return len(document)
        finally:
            document.close()


def page_image(path, number, width, cache_dir):
    """Strona (od 1) jako PNG o podanej szerokości; wynik zostaje w cache."""
    cached = cache_dir / path.name / f"{number}-{width}.png"
    if cached.exists():
        return cached.read_bytes()
    with _lock:
        try:
            document = pdfium.PdfDocument(path)
        except pdfium.PdfiumError as error:
            raise WikiError("Nie da się otworzyć tego PDF-a.", 422) from error
        try:
            if not 1 <= number <= len(document):
                raise WikiError(f"Dokument ma strony od 1 do {len(document)}.", 404)
            page = document[number - 1]
            image = page.render(scale=width / page.get_width()).to_pil().convert("RGB")
        finally:
            document.close()
    data = encode(image, "PNG")
    cached.parent.mkdir(parents=True, exist_ok=True)
    temp = cached.with_suffix(f".{threading.get_ident()}.tmp")
    temp.write_bytes(data)
    temp.replace(cached)
    return data


def encode(image, kind):
    out = io.BytesIO()
    image.save(out, kind, **({"quality": 85} if kind == "JPEG" else {"optimize": True}))
    return out.getvalue()


def for_claude(data, width=1600):
    """Obraz w mniejszym z dwóch formatów: (bajty, mime)."""
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (OSError, Image.DecompressionBombError) as error:
        raise WikiError("Nie da się odczytać tego obrazu.", 422) from error
    image.thumbnail((width, width * 2))
    image = image.convert("RGB")
    png, jpeg = encode(image, "PNG"), encode(image, "JPEG")
    return (png, "image/png") if len(png) <= len(jpeg) else (jpeg, "image/jpeg")
