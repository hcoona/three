"""Repository automation commands."""

import sys

# CPython -m initializes the package before loading its __main__ module.
# For the private delimiter call, bypass timestamp caches from that point,
# not just from inside an entry module that might itself already be stale.
if sys.argv[:2] == ["-m", "--"]:
    sys.dont_write_bytecode = True
    sys.pycache_prefix = __file__
