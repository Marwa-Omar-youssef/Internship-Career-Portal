"""Adapter pattern (Bonus 1D) for the third-party PDF library.

The rest of the code asks one question, "is this upload a readable PDF?",
through PdfInspector. Only this module knows that pypdf answers it, so
replacing pypdf (or adapting to a new version of its API) changes one file.
"""
from pypdf import PdfReader


class PdfInspector:
    """The interface the application uses (the Adapter's 'target')."""

    def is_readable(self, stream):
        raise NotImplementedError

    def page_count(self, stream):
        raise NotImplementedError


class PypdfAdapter(PdfInspector):
    """Adapts pypdf.PdfReader (the 'adaptee') to PdfInspector."""

    def _open(self, stream):
        stream.seek(0)
        return PdfReader(stream, strict=True)

    def is_readable(self, stream):
        """True only for an unencrypted PDF that parses, has pages and a document catalog."""
        try:
            pdf = self._open(stream)
            if pdf.is_encrypted or not pdf.pages:
                return False
            return pdf.trailer['/Root'].get('/Type') == '/Catalog'
        except Exception:
            return False
        finally:
            stream.seek(0)

    def page_count(self, stream):
        """Number of pages, or 0 if the file cannot be read."""
        try:
            return len(self._open(stream).pages)
        except Exception:
            return 0
        finally:
            stream.seek(0)


pdf_inspector = PypdfAdapter()
