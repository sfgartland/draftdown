-- Top-down traversal so a Note is seen *before* its children: this lets us know
-- whether an inline draftnote sits inside a footnote and render it differently.
-- (Global, not local — pandoc reads the global `traverse` to set filter order.)
traverse = 'topdown'

-- Depth of footnote nesting we are currently inside (0 = body text).
local note_depth = 0

-- Editorial notes are authored as fenced code blocks: ```draftnote / ```keepnote.
-- Their body is markdown prose meant to render inside a styled box (tcolorbox in
-- LaTeX, a custom-style Div in docx), so we re-parse the fenced text as markdown.
local function render_note(el, latex_env, docx_style)
  local blocks = pandoc.read(el.text, 'markdown').blocks
  if FORMAT:match('latex') then
    table.insert(blocks, 1, pandoc.RawBlock('latex', '\\begin{' .. latex_env .. '}'))
    table.insert(blocks, pandoc.RawBlock('latex', '\\end{' .. latex_env .. '}'))
    return blocks
  elseif FORMAT:match('docx') then
    local div = pandoc.Div(blocks)
    div.attributes['custom-style'] = docx_style
    return div
  end
  -- Other formats (e.g. plain markdown): leave the code block untouched.
  return nil
end

-- A draft/keep note that sits inside a footnote cannot be a box (tcolorbox breaks
-- in footnotes), so it is flattened to an inline-styled run that stays in the note.
local function render_note_inline(el, latex_cmd, docx_style)
  local inlines = pandoc.utils.blocks_to_inlines(pandoc.read(el.text, 'markdown').blocks)
  if FORMAT:match('latex') then
    table.insert(inlines, 1, pandoc.RawInline('latex', latex_cmd .. '{'))
    table.insert(inlines, pandoc.RawInline('latex', '}'))
    return pandoc.Plain(inlines)
  elseif FORMAT:match('docx') then
    local span = pandoc.Span(inlines)
    span.attributes['custom-style'] = docx_style
    return pandoc.Plain({span})
  end
  return pandoc.Plain(inlines)
end

function CodeBlock(el)
  local kind
  if el.classes:includes('draftnote') then
    kind = { 'draftnote', 'Draftnote' }
  elseif el.classes:includes('keepnote') then
    kind = { 'keepnote', 'Keepnote' }
  else
    return nil
  end
  if note_depth > 0 then
    return render_note_inline(el, '\\draftinline', 'DraftnoteFootnote')
  end
  return render_note(el, kind[1], kind[2])
end

-- Inline draftnotes: `draftnote ...` or `? ...`.
--   * In body text they become a numbered draft footnote (own D-counter).
--   * Inside a footnote a nested footnote is impossible, so we instead render
--     them inline with the draftnote background colour, staying in the parent note.
function Code(el)
  local note_text = el.text:match('^draftnote%s+(.*)') or el.text:match('^%?%s+(.*)')
  if not note_text then return nil end

  local inlines = pandoc.read(note_text, 'markdown').blocks[1].content
  local inside_footnote = note_depth > 0

  if FORMAT:match('latex') then
    local cmd = inside_footnote and '\\draftinline{' or '\\draftfootnote{'
    table.insert(inlines, 1, pandoc.RawInline('latex', cmd))
    table.insert(inlines, pandoc.RawInline('latex', '}'))
    return inlines
  elseif FORMAT:match('docx') then
    local span = pandoc.Span(inlines)
    span.attributes['custom-style'] = 'DraftnoteFootnote'
    if inside_footnote then
      -- Stay inline inside the parent footnote, styled with the draft shading.
      return span
    end
    return pandoc.Note({pandoc.Plain({span})})
  else
    if inside_footnote then
      return inlines
    end
    return pandoc.Note({pandoc.Plain(inlines)})
  end
end

-- Track footnote context. We walk the children ourselves (so the depth flag is
-- live while Span fires on them) and return `false` to stop the top-down
-- traversal from descending again and double-processing.
function Note(el)
  note_depth = note_depth + 1
  local walked = el:walk({ Span = Span, Note = Note, Div = Div })
  note_depth = note_depth - 1
  return walked, false
end

function Div(el)
  if el.classes:includes('draftnote') then
    if FORMAT:match('latex') then
      table.insert(el.content, 1, pandoc.RawBlock('latex', '\\begin{draftnote}'))
      table.insert(el.content, pandoc.RawBlock('latex', '\\end{draftnote}'))
    elseif FORMAT:match('docx') then
      el.attributes['custom-style'] = 'Draftnote'
    end
    return el
  elseif el.classes:includes('keepnote') then
    if FORMAT:match('latex') then
      table.insert(el.content, 1, pandoc.RawBlock('latex', '\\begin{keepnote}'))
      table.insert(el.content, pandoc.RawBlock('latex', '\\end{keepnote}'))
    elseif FORMAT:match('docx') then
      el.attributes['custom-style'] = 'Keepnote'
    end
    return el
  end
end

local critic_latex_cmd = {
  criticIns = 'criticIns',
  criticDel = 'criticDel',
  criticHighlight = 'criticHighlight',
  criticComment = 'criticComment',
}

local critic_docx_style = {
  criticIns = 'CriticInsertion',
  criticDel = 'CriticDeletion',
  criticHighlight = 'CriticHighlight',
  criticComment = 'CriticComment',
}

function Span(el)
  if el.classes:includes('draftnote-inline') then
    local inside_footnote = note_depth > 0
    if FORMAT:match('latex') then
      local cmd = inside_footnote and '\\draftinline{' or '\\draftfootnote{'
      table.insert(el.content, 1, pandoc.RawInline('latex', cmd))
      table.insert(el.content, pandoc.RawInline('latex', '}'))
      return el.content
    elseif FORMAT:match('docx') then
      el.attributes['custom-style'] = 'DraftnoteFootnote'
      if inside_footnote then
        return el
      end
      return pandoc.Note({pandoc.Plain({el})})
    else
      if inside_footnote then
        return el.content
      end
      return pandoc.Note({pandoc.Plain(el.content)})
    end
  end

  for class, cmd in pairs(critic_latex_cmd) do
    if el.classes:includes(class) then
      if FORMAT:match('latex') then
        table.insert(el.content, 1, pandoc.RawInline('latex', '\\' .. cmd .. '{'))
        table.insert(el.content, pandoc.RawInline('latex', '}'))
        return el.content
      elseif FORMAT:match('docx') then
        el.attributes['custom-style'] = critic_docx_style[class]
        return el
      end
    end
  end
end

-- Raw LaTeX authored in the draft (e.g. the `\newpage` before the bibliography)
-- is meaningless outside the PDF build. The docx writer drops it on its own, but
-- the markdown writer can represent it and so writes it back out as a literal
-- `\newpage`{=latex} in the generated .md. Drop it explicitly instead.
function RawInline(el)
  if el.format:match('tex') and not FORMAT:match('latex') then
    return {}
  end
end

function RawBlock(el)
  if el.format:match('tex') and not FORMAT:match('latex') then
    return {}
  end
end
