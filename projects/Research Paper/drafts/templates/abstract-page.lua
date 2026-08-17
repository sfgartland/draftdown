local function docx_page_break()
  return pandoc.RawBlock(
    'openxml',
    '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
  )
end

function Meta(meta)
  local abstract_file = meta['abstract-file']
  if abstract_file == nil then
    return meta
  end

  local path = pandoc.utils.stringify(abstract_file)
  local handle, open_error = io.open(path, 'r')
  if handle == nil then
    error('Unable to read abstract file ' .. path .. ': ' .. open_error)
  end

  local source = handle:read('*a')
  handle:close()

  local blocks = pandoc.read(source, 'markdown').blocks
  local heading
  if FORMAT == 'docx' then
    heading = pandoc.Div(
      {pandoc.Para({pandoc.Str('Abstract')})},
      pandoc.Attr('', {}, {['custom-style'] = 'Abstract Title'})
    )
  else
    heading = pandoc.Header(
      1,
      pandoc.Inlines({pandoc.Str('Abstract')}),
      pandoc.Attr('', {'unnumbered', 'unlisted'}, {})
    )
  end
  table.insert(blocks, 1, heading)

  local abstract_word_count = meta['abstract-word-count']
  local abstract_char_count = meta['abstract-char-count']
  if abstract_word_count ~= nil then
    if FORMAT == 'latex' then
      table.insert(blocks, pandoc.RawBlock('latex', '\\vfill'))
    end
    -- "Abstract word count: 409 words (2,730 characters)." The label names the
    -- abstract because the body carries its own count statement of the same
    -- shape; the character count is there for limits stated in characters.
    local inlines = {
      pandoc.Strong({
        pandoc.Str('Abstract'),
        pandoc.Space(),
        pandoc.Str('word'),
        pandoc.Space(),
        pandoc.Str('count:')
      }),
      pandoc.Space(),
      pandoc.Str(pandoc.utils.stringify(abstract_word_count)),
      pandoc.Space(),
      pandoc.Str('words')
    }
    if abstract_char_count ~= nil then
      table.insert(inlines, pandoc.Space())
      table.insert(
        inlines,
        pandoc.Str(
          '(' .. pandoc.utils.stringify(abstract_char_count) .. ' characters)'
        )
      )
    end
    table.insert(inlines, pandoc.Str('.'))
    table.insert(blocks, pandoc.Para(inlines))
  end
  meta['abstract-word-count'] = nil
  meta['abstract-char-count'] = nil

  if FORMAT == 'docx' then
    -- Pandoc's DOCX template otherwise adds its own localized title before
    -- these blocks, which would duplicate the heading and precede the break.
    meta['abstract-title'] = pandoc.MetaString('')
    table.insert(blocks, 1, docx_page_break())
    table.insert(blocks, docx_page_break())
  end

  meta.abstract = pandoc.MetaBlocks(blocks)
  meta['abstract-file'] = nil
  return meta
end
