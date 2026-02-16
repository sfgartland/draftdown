import bibtexparser
bib_str = """
@article{key1,
  author = {Hegel},
  title = {Test Title},
  year = {2020}
}
"""
library = bibtexparser.parse_string(bib_str)
entry = library.entries[0]
print(f"Type of entry: {type(entry)}")
print(f"entry.get('author'): {entry.get('author')}")
print(f"Type of author: {type(entry.get('author'))}")
print(f"str(author): {str(entry.get('author'))}")
