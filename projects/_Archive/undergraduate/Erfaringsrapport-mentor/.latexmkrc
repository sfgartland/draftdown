# latexmkrc to compile with XeLaTeX and store all auxiliary files in "latex-build/"
$pdf_mode = 4; # directly generate PDF output

# Output folder for auxiliary and generated files
$out_dir = 'latex-build';

# XeLaTeX command with synctex and nonstopmode flags
$pdflatex = "xelatex -interaction=nonstopmode -file-line-error -synctex=1 %O -output-directory=$out_dir %S";

# Default latex compiler set to XeLaTeX
$latex = $pdflatex;

# Maximum number of repetitions to resolve references and TOC
$max_repeat = 5;

# List of generated extensions managed by latexmk
@generated_exts = qw(aux log out toc fls fdb_latexmk synctex.gz);