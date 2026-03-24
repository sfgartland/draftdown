function Div(el)
  if el.classes:includes('draftnote') then
    table.insert(el.content, 1, pandoc.RawBlock('latex', '\\begin{draftnote}'))
    table.insert(el.content, pandoc.RawBlock('latex', '\\end{draftnote}'))
    return el
  end
end
