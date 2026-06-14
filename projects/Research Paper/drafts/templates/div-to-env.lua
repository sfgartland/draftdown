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

function CodeBlock(el)
  if el.classes:includes('draftnote') then
    return render_note(el, 'draftnote', 'Draftnote')
  elseif el.classes:includes('keepnote') then
    return render_note(el, 'keepnote', 'Keepnote')
  end
end

function Code(el)
  local note_text = el.text:match('^draftnote%s+(.*)') or el.text:match('^%?%s+(.*)')
  if note_text then
    local inlines = pandoc.read(note_text, 'markdown').blocks[1].content
    if FORMAT:match('latex') then
      table.insert(inlines, 1, pandoc.RawInline('latex', '\\draftfootnote{'))
      table.insert(inlines, pandoc.RawInline('latex', '}'))
      return inlines
    elseif FORMAT:match('docx') then
      local span = pandoc.Span(inlines)
      span.attributes['custom-style'] = 'DraftnoteFootnote'
      return pandoc.Note({pandoc.Plain({span})})
    else
      return pandoc.Note({pandoc.Plain(inlines)})
    end
  end
end

-- Backward compatibility: still honour the legacy ::: draftnote / ::: keepnote divs.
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
