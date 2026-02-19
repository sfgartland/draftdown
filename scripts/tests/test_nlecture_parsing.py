
import unittest
import bibtexparser
from bibtexparser.middlewares import LatexDecodingMiddleware

# Mock BibTeX entry
MOCK_BIB = """
@article{resem_deboer_grundlage_2,
 title = {Fichte: {{Grundlage}} (Part 2)},
 author = {},
 namea = {Boer, Karin and de, prefix=de, useprefix=true},
 nameatype = {collaborator},
 date = {2026-02-26},
 eventtitle = {{ReSem}} – Early Reception of Kant,
 venue = {Leuven},
 note = {Week 3}
}
"""

def get_val(entry, field_name, default=''):
    val = entry.fields_dict.get(field_name)
    if val:
        return val.value
    return default

def get_author_or_collaborator(entry):
    # Try author first
    auth = get_val(entry, 'author')
    if auth: return auth
    
    # Try namea (collaborator)
    namea = get_val(entry, 'namea')
    if namea: return namea
    
    return "Unknown"

class TestLectureParsing(unittest.TestCase):
    def setUp(self):
        self.library = bibtexparser.parse_string(MOCK_BIB)
        self.entry = self.library.entries[0]

    def test_parsing(self):
        # Title
        self.assertEqual(get_val(self.entry, 'title'), "Fichte: {{Grundlage}} (Part 2)")
        
        # Author/Collaborator
        # Note: raw namea value check. logic to parse names usually done by bibtexparser or manually
        # Here checking extraction
        self.assertTrue("Boer" in get_author_or_collaborator(self.entry))
        
        # Date
        self.assertEqual(get_val(self.entry, 'date'), "2026-02-26")
        
        # Event Title (Upstream)
        self.assertEqual(get_val(self.entry, 'eventtitle'), "{{ReSem}} – Early Reception of Kant")
        
        # Note (Description)
        self.assertEqual(get_val(self.entry, 'note'), "Week 3")

if __name__ == '__main__':
    unittest.main()
