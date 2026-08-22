"""Make the package importable when the suite runs from the public repo.

In the vault the root conftest handles this; standalone, this is what lets
`pytest` work in a fresh clone with no install.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
