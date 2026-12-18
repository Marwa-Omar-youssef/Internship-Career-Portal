"""Small python-docx helpers shared by the SRS v2.0 and Design v2.0 generators."""
import copy

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

HIGHLIGHT = 'FFF2B3'   # light yellow: marks what is new or changed in version 2.0


def clone(template_p, parts):
    """Copy a paragraph (keeping its style, numbering and first-run format) with new text.

    parts: a string, or a list of (text, bold) pairs."""
    el = copy.deepcopy(template_p._p)
    runs = el.findall(qn('w:r'))
    model = copy.deepcopy(runs[0]) if runs else OxmlElement('w:r')
    for child in list(el):
        if child.tag != qn('w:pPr'):
            el.remove(child)
    if isinstance(parts, str):
        parts = [(parts, None)]
    for text, bold in parts:
        r = copy.deepcopy(model)
        for child in list(r):
            if child.tag != qn('w:rPr'):
                r.remove(child)
        rpr = r.find(qn('w:rPr'))
        if bold is not None:
            if rpr is None:
                rpr = OxmlElement('w:rPr'); r.insert(0, rpr)
            for b in rpr.findall(qn('w:b')) + rpr.findall(qn('w:bCs')):
                rpr.remove(b)
            if bold:
                rpr.insert(0, OxmlElement('w:b'))
        t = OxmlElement('w:t'); t.set(qn('xml:space'), 'preserve'); t.text = text
        r.append(t); el.append(r)
    return el


def shade(el, fill=HIGHLIGHT):
    """Give a paragraph element a background colour (used to highlight v2.0 changes)."""
    ppr = el.find(qn('w:pPr'))
    if ppr is None:
        ppr = OxmlElement('w:pPr'); el.insert(0, ppr)
    for old in ppr.findall(qn('w:shd')):
        ppr.remove(old)
    shd = OxmlElement('w:shd'); shd.set(qn('w:val'), 'clear'); shd.set(qn('w:color'), 'auto'); shd.set(qn('w:fill'), fill)
    # schema order: shd comes after pBdr/numPr/spacing-like elements; appending before rPr is accepted by Word
    rpr = ppr.find(qn('w:rPr'))
    (rpr.addprevious if rpr is not None else ppr.append)(shd)
    return el


def insert_after(anchor_el, elements):
    for el in elements:
        anchor_el.addnext(el); anchor_el = el
    return anchor_el


def keep_full_resolution_pictures(document):
    """Tell Word not to compress pictures, so diagrams keep their resolution in the exported PDF."""
    settings = document.settings.element
    if settings.find(qn('w:doNotAutoCompressPictures')) is None:
        settings.append(OxmlElement('w:doNotAutoCompressPictures'))
