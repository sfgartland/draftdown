function Div(el)
  if el.classes:includes('draftnote') then
    if FORMAT:match('latex') then
      table.insert(el.content, 1, pandoc.RawBlock('latex', '\\begin{draftnote}'))
      table.insert(el.content, pandoc.RawBlock('latex', '\\end{draftnote}'))
    elseif FORMAT:match('docx') then
      el.attributes['custom-style'] = 'Draftnote'
    end
    return el
  end
end
