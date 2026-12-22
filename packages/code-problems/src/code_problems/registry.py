"""Every problem kit, by the name a problem file gives it (M6.7 spec, M6PR.1). Adding one is a
reviewed change: a module beside these, with its class, and its schema."""

from collections.abc import Mapping

from code_problems import count_kmers, de_bruijn_edges  # noqa: F401
from code_problems.kit import Kit

# Each kit registers itself as its module is read (part 8 spec, K4).
KITS: Mapping[str, Kit] = Kit.KITS
