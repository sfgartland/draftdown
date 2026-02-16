import bibtexparser
from bibtexparser.middlewares import LatexDecodingMiddleware

latex_str = r"""
@article{key1,
  title = {The {{Covid-19}} Pandemic},
  author = {Schr\"{o}dinger, Erwin},
  year = {2020}
}
"""

print("1. Parsing WITHOUT middleware (fast)...")
library = bibtexparser.parse_string(latex_str)
entry = library.entries[0]
print(f"Raw Title: {entry['title']}")

print("\n2. Applying middleware manually to this entry...")
# Check if middleware has a method to process a single entry
middleware = LatexDecodingMiddleware()
# In v2, middlewares usually have .transform_entry(entry, library) or similar
# Let's try to inspect it or just run it via a new library transform
try:
    if hasattr(middleware, 'transform_entry'):
        print("transform_entry found, using it...")
        output_entry = middleware.transform_entry(entry, library)
        print(f"Decoded Title: {output_entry['title']}")
    else:
        print("transform_entry NOT found. Trying creating a temp library...")
        # Create a new library with just this entry
        temp_lib = bibtexparser.Library()
        temp_lib.add(entry)
        # Apply middleware
        # library.transform equivalent?
        # or parse_string again?
        # Actually middleware is usually applied during parsing or via .transform()
        # let's try calling the transformation manually
        # LatexDecodingMiddleware might implement `transform_entry`
        print(f"Middleware dir: {dir(middleware)}")
except Exception as e:
    print(f"Error: {e}")
