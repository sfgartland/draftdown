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
