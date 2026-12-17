# Interface provided by the sample's Hatch build hook.

RAW_VERSION: str
SIMPLE_VERSION: str
SEMVER2: str
GIT_COMMIT: str
PEP440_VERSION: str
VERSION_TUPLE: tuple[object, ...]
__version__: str

def pep440_version(value: str) -> str: ...
