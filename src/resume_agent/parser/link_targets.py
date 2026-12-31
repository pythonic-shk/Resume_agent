"""Output the address a link opens, not the words printed over it."""
import re
from typing import List, Sequence

_ADDRESS = re.compile(r"^(?:https?://|www\.)\S+$|^[\w-]+(?:\.[\w-]+)+(?:/\S*)?$", re.I)


def bare(url: str) -> str:
    """An address without scheme, "www" and final slash, for comparing."""
    return re.sub(r"^(https?://)?(www\.)?|/$", "", url.casefold())


class LinkTextResolver:
    def shown_text_only(self, visible: str, targets: Sequence[str]) -> bool:
        """"site.com" printed over a link that opens "site.com/engineer" is only its label."""
        shown = bare(visible)
        return all(bare(t) != shown for t in targets) and any(bare(t).startswith(shown + "/") for t in targets)

    def section_items(self, items: Sequence[str], targets: Sequence[str]) -> List[str]:
        """The items of a "Links" section, with each label replaced by the address behind it."""
        targets = [t for t in targets if not re.match(r"(mailto|tel):", t, re.I)]
        if not targets:
            return list(items)
        words = " ".join(bare(t) for t in targets)
        kept = [i for i in items
                if not (_ADDRESS.match(i) and any(bare(i) == bare(t) for t in targets))
                and not (not _ADDRESS.match(i) and any(w in words for w in re.findall(r"\w{3,}", i.casefold())))]
        return list(dict.fromkeys(kept + targets))
