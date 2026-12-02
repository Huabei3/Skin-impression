# -*- coding: utf-8 -*-
"""Dump all text (shapes, tables, notes) from a pptx with exact unicode."""
import sys
from pptx import Presentation

SRC = r"D:\work\secondYearMaster\apply\cold email\slides\meeting+slides8.3Artusi.pptx"
OUT = r"d:\work\VIVOSkinExpe\deepskin\_pptx_dump.txt"

def dump_runs(shape):
    """Recursively collect all paragraphs from a shape (incl. grouped)."""
    lines = []
    try:
        if shape.has_table:
            tbl = shape.table
            lines.append("[TABLE %dx%d]" % (len(tbl.rows), len(tbl.columns)))
            for r in tbl.rows:
                cells = [c.text for c in r.cells]
                lines.append(" | ".join(cells))
            return lines
        if shape.shape_type == 6:  # GROUP
            for sh in shape.shapes:
                lines.extend(dump_runs(sh))
            return lines
        if shape.has_text_frame:
            for para in shape.text_frame.paragraphs:
                runs_txt = "".join(r.text for r in para.runs)
                if runs_txt:
                    lines.append(runs_txt)
                else:
                    lines.append(para.text)
    except Exception as e:
        lines.append("<ERR %s>" % e)
    return lines

prs = Presentation(SRC)
with open(OUT, "w", encoding="utf-8") as f:
    for i, slide in enumerate(prs.slides, 1):
        f.write("=" * 60 + "\n")
        f.write("SLIDE %d  layout=%s\n" % (i, slide.slide_layout.name))
        f.write("=" * 60 + "\n")
        for shape in slide.shapes:
            name = shape.shape_type
            try:
                stype = str(shape.shape_type)
            except Exception:
                stype = "?"
            f.write("  [shape type=%s name=%r]\n" % (stype, shape.name))
            for ln in dump_runs(shape):
                f.write("    %s\n" % ln)
        # notes
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text
            f.write("  --- NOTES ---\n")
            for ln in notes.split("\n"):
                f.write("    N| %s\n" % ln)
        # layout text
        for shape in slide.slide_layout.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                f.write("  [layout-shape %r] %s\n" % (shape.name, shape.text_frame.text))
print("done ->", OUT)
