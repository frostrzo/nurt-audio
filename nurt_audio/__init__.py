__version__ = "1.0.5"

# pyatv 0.18 is written against srptools 1.x; srptools 2.0 changed its API (keyword-only
# arguments, str instead of bytes) and breaks HomePod pairing. Ship the known-good copy and
# make sure it is the one that gets imported.
import os as _os
import sys as _sys

_vendor = _os.path.join(_os.path.dirname(__file__), "_vendor")
if _vendor not in _sys.path:
    _sys.path.insert(0, _vendor)
_sys.modules.pop("srptools", None)
