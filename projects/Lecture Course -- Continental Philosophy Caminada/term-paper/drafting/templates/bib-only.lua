-- Keeps only the citeproc-generated bibliography, discarding everything else.
-- Used by generate_draft.py to count the reference list's words, which this
-- assignment counts inside the word limit. Must be passed AFTER --citeproc on
-- the pandoc command line, so the `#refs` div has been filled by then.
function Pandoc(doc)
  local refs = {}
  for _, block in ipairs(doc.blocks) do
    if block.t == 'Div' and block.identifier == 'refs' then
      refs = block.content
    end
  end
  return pandoc.Pandoc(refs, doc.meta)
end
