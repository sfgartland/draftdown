#!/usr/bin/env python3
import subprocess
import os

DIR = os.path.dirname(os.path.abspath(__file__))
REF_DOC = os.path.join(DIR, "template_testing-word.docx")

files = {
    "reflection-on-marion-discussion.md": "Phil. of God -- Reflection on Marion Discussion -- Severin Gartland",
    "reflections-on-presentation-question.md": "Phil. of God -- Reflection on My Presentation Question -- Severin Gartland",
    "term-paper-marion-kant-intensive-magnitude.md": "Phil. of God -- Outline for Final Paper -- Severin Gartland",
}

for src, name in files.items():
    src_path = os.path.join(DIR, src)
    out_path = os.path.join(DIR, f"{name}.docx")
    subprocess.run([
        "pandoc", src_path,
        "-o", out_path,
        "--reference-doc", REF_DOC,
    ], check=True)
    print(f"Created: {name}.docx")
