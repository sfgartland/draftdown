OUTDIR = built-documents

.PHONEY: all clean proposal

define pandoc_command
pandoc  -f markdown -t latex --template='$(2)' -o $(3) -s $(1) --biblatex
endef

define latexmk_command
latexmk -synctex=1 -interaction=nonstopmode -file-line-error -lualatex -outdir=$(OUTDIR) -aux-directory=latex-build $(1)
endef

$(OUTDIR)/%.tex: %.md template_%.tex
	@echo "Converting $< to $@ using template $(word 2, $^)"
	pandoc  --from markdown+pipe_tables+footnotes+inline_notes --biblatex -s $< --template=$(word 2, $^) -o $@

%.pdf: %.tex
	@echo "Compiling $< to $@"
	latexmk -synctex=1 -interaction=nonstopmode -file-line-error -lualatex -outdir=$(OUTDIR) -aux-directory=latex-build $<
# %.pdf: %.tex template_%.tex


	

Proposal/bachelor-proposal.pdf: Proposal/bachelor-proposal.md
#  $(call pandoc_command,Proposal/bachelor-proposal.md,Proposal/template_proposal.tex,Proposal/bachelor-proposal.tex)
# $(call latexmk_command,Proposal/bachelor-proposal.tex)#

utkast.pdf: Forsteutkast/Skisse.md template_utkast.tex
	$(call pandoc_command,Forsteutkast/Skisse.md,template_utkast.tex,$(OUTDIR)/utkast.tex)
	$(call latexmk_command,$(OUTDIR)/utkast.tex)


Litteraturliste.pdf: Litteraturliste.tex
	$(call latexmk_command,Litteraturliste.tex)

Andreutkast.pdf: "Andreutkast/Andreutkast utkast 1.md" template_utkast.tex


clean:
	latexmk -CA