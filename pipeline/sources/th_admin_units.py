"""Thailand's administrative units: the 77 provinces (76 changwat and Bangkok) and their codes.

Codes are the two-digit province codes of the Ministry of Interior (TIS 1099), the same numbers the Department of
Provincial Administration (DOPA), the National Statistical Office and HDX COD-AB (P-code "TH" + code) use.
English names are the official romanisation (RTGS) as the Royal Thai Government writes them.
"""

from __future__ import annotations

import re
import unicodedata

PROVINCES = [  # (code, English name (RTGS), Thai name, region)
    ("10", "Bangkok", "\u0e01\u0e23\u0e38\u0e07\u0e40\u0e17\u0e1e\u0e21\u0e2b\u0e32\u0e19\u0e04\u0e23", "bkk"),
    ("11", "Samut Prakan", "\u0e2a\u0e21\u0e38\u0e17\u0e23\u0e1b\u0e23\u0e32\u0e01\u0e32\u0e23", "central"),
    ("12", "Nonthaburi", "\u0e19\u0e19\u0e17\u0e1a\u0e38\u0e23\u0e35", "central"),
    ("13", "Pathum Thani", "\u0e1b\u0e17\u0e38\u0e21\u0e18\u0e32\u0e19\u0e35", "central"),
    ("14", "Phra Nakhon Si Ayutthaya", "\u0e1e\u0e23\u0e30\u0e19\u0e04\u0e23\u0e28\u0e23\u0e35\u0e2d\u0e22\u0e38\u0e18\u0e22\u0e32", "central"),
    ("15", "Ang Thong", "\u0e2d\u0e48\u0e32\u0e07\u0e17\u0e2d\u0e07", "central"),
    ("16", "Lop Buri", "\u0e25\u0e1e\u0e1a\u0e38\u0e23\u0e35", "central"),
    ("17", "Sing Buri", "\u0e2a\u0e34\u0e07\u0e2b\u0e4c\u0e1a\u0e38\u0e23\u0e35", "central"),
    ("18", "Chai Nat", "\u0e0a\u0e31\u0e22\u0e19\u0e32\u0e17", "central"),
    ("19", "Saraburi", "\u0e2a\u0e23\u0e30\u0e1a\u0e38\u0e23\u0e35", "central"),
    ("20", "Chon Buri", "\u0e0a\u0e25\u0e1a\u0e38\u0e23\u0e35", "east"),
    ("21", "Rayong", "\u0e23\u0e30\u0e22\u0e2d\u0e07", "east"),
    ("22", "Chanthaburi", "\u0e08\u0e31\u0e19\u0e17\u0e1a\u0e38\u0e23\u0e35", "east"),
    ("23", "Trat", "\u0e15\u0e23\u0e32\u0e14", "east"),
    ("24", "Chachoengsao", "\u0e09\u0e30\u0e40\u0e0a\u0e34\u0e07\u0e40\u0e17\u0e23\u0e32", "east"),
    ("25", "Prachin Buri", "\u0e1b\u0e23\u0e32\u0e08\u0e35\u0e19\u0e1a\u0e38\u0e23\u0e35", "east"),
    ("26", "Nakhon Nayok", "\u0e19\u0e04\u0e23\u0e19\u0e32\u0e22\u0e01", "central"),
    ("27", "Sa Kaeo", "\u0e2a\u0e23\u0e30\u0e41\u0e01\u0e49\u0e27", "east"),
    ("30", "Nakhon Ratchasima", "\u0e19\u0e04\u0e23\u0e23\u0e32\u0e0a\u0e2a\u0e35\u0e21\u0e32", "northeast"),
    ("31", "Buri Ram", "\u0e1a\u0e38\u0e23\u0e35\u0e23\u0e31\u0e21\u0e22\u0e4c", "northeast"),
    ("32", "Surin", "\u0e2a\u0e38\u0e23\u0e34\u0e19\u0e17\u0e23\u0e4c", "northeast"),
    ("33", "Si Sa Ket", "\u0e28\u0e23\u0e35\u0e2a\u0e30\u0e40\u0e01\u0e29", "northeast"),
    ("34", "Ubon Ratchathani", "\u0e2d\u0e38\u0e1a\u0e25\u0e23\u0e32\u0e0a\u0e18\u0e32\u0e19\u0e35", "northeast"),
    ("35", "Yasothon", "\u0e22\u0e42\u0e2a\u0e18\u0e23", "northeast"),
    ("36", "Chaiyaphum", "\u0e0a\u0e31\u0e22\u0e20\u0e39\u0e21\u0e34", "northeast"),
    ("37", "Amnat Charoen", "\u0e2d\u0e33\u0e19\u0e32\u0e08\u0e40\u0e08\u0e23\u0e34\u0e0d", "northeast"),
    ("38", "Bueng Kan", "\u0e1a\u0e36\u0e07\u0e01\u0e32\u0e2c", "northeast"),
    ("39", "Nong Bua Lam Phu", "\u0e2b\u0e19\u0e2d\u0e07\u0e1a\u0e31\u0e27\u0e25\u0e33\u0e20\u0e39", "northeast"),
    ("40", "Khon Kaen", "\u0e02\u0e2d\u0e19\u0e41\u0e01\u0e48\u0e19", "northeast"),
    ("41", "Udon Thani", "\u0e2d\u0e38\u0e14\u0e23\u0e18\u0e32\u0e19\u0e35", "northeast"),
    ("42", "Loei", "\u0e40\u0e25\u0e22", "northeast"),
    ("43", "Nong Khai", "\u0e2b\u0e19\u0e2d\u0e07\u0e04\u0e32\u0e22", "northeast"),
    ("44", "Maha Sarakham", "\u0e21\u0e2b\u0e32\u0e2a\u0e32\u0e23\u0e04\u0e32\u0e21", "northeast"),
    ("45", "Roi Et", "\u0e23\u0e49\u0e2d\u0e22\u0e40\u0e2d\u0e47\u0e14", "northeast"),
    ("46", "Kalasin", "\u0e01\u0e32\u0e2c\u0e2a\u0e34\u0e19\u0e18\u0e38\u0e4c", "northeast"),
    ("47", "Sakon Nakhon", "\u0e2a\u0e01\u0e25\u0e19\u0e04\u0e23", "northeast"),
    ("48", "Nakhon Phanom", "\u0e19\u0e04\u0e23\u0e1e\u0e19\u0e21", "northeast"),
    ("49", "Mukdahan", "\u0e21\u0e38\u0e01\u0e14\u0e32\u0e2b\u0e32\u0e23", "northeast"),
    ("50", "Chiang Mai", "\u0e40\u0e0a\u0e35\u0e22\u0e07\u0e43\u0e2b\u0e21\u0e48", "north"),
    ("51", "Lamphun", "\u0e25\u0e33\u0e1e\u0e39\u0e19", "north"),
    ("52", "Lampang", "\u0e25\u0e33\u0e1b\u0e32\u0e07", "north"),
    ("53", "Uttaradit", "\u0e2d\u0e38\u0e15\u0e23\u0e14\u0e34\u0e15\u0e16\u0e4c", "north"),
    ("54", "Phrae", "\u0e41\u0e1e\u0e23\u0e48", "north"),
    ("55", "Nan", "\u0e19\u0e48\u0e32\u0e19", "north"),
    ("56", "Phayao", "\u0e1e\u0e30\u0e40\u0e22\u0e32", "north"),
    ("57", "Chiang Rai", "\u0e40\u0e0a\u0e35\u0e22\u0e07\u0e23\u0e32\u0e22", "north"),
    ("58", "Mae Hong Son", "\u0e41\u0e21\u0e48\u0e2e\u0e48\u0e2d\u0e07\u0e2a\u0e2d\u0e19", "north"),
    ("60", "Nakhon Sawan", "\u0e19\u0e04\u0e23\u0e2a\u0e27\u0e23\u0e23\u0e04\u0e4c", "north"),
    ("61", "Uthai Thani", "\u0e2d\u0e38\u0e17\u0e31\u0e22\u0e18\u0e32\u0e19\u0e35", "north"),
    ("62", "Kamphaeng Phet", "\u0e01\u0e33\u0e41\u0e1e\u0e07\u0e40\u0e1e\u0e0a\u0e23", "north"),
    ("63", "Tak", "\u0e15\u0e32\u0e01", "north"),
    ("64", "Sukhothai", "\u0e2a\u0e38\u0e42\u0e02\u0e17\u0e31\u0e22", "north"),
    ("65", "Phitsanulok", "\u0e1e\u0e34\u0e29\u0e13\u0e38\u0e42\u0e25\u0e01", "north"),
    ("66", "Phichit", "\u0e1e\u0e34\u0e08\u0e34\u0e15\u0e23", "north"),
    ("67", "Phetchabun", "\u0e40\u0e1e\u0e0a\u0e23\u0e1a\u0e39\u0e23\u0e13\u0e4c", "north"),
    ("70", "Ratchaburi", "\u0e23\u0e32\u0e0a\u0e1a\u0e38\u0e23\u0e35", "central"),
    ("71", "Kanchanaburi", "\u0e01\u0e32\u0e0d\u0e08\u0e19\u0e1a\u0e38\u0e23\u0e35", "central"),
    ("72", "Suphan Buri", "\u0e2a\u0e38\u0e1e\u0e23\u0e23\u0e13\u0e1a\u0e38\u0e23\u0e35", "central"),
    ("73", "Nakhon Pathom", "\u0e19\u0e04\u0e23\u0e1b\u0e10\u0e21", "central"),
    ("74", "Samut Sakhon", "\u0e2a\u0e21\u0e38\u0e17\u0e23\u0e2a\u0e32\u0e04\u0e23", "central"),
    ("75", "Samut Songkhram", "\u0e2a\u0e21\u0e38\u0e17\u0e23\u0e2a\u0e07\u0e04\u0e23\u0e32\u0e21", "central"),
    ("76", "Phetchaburi", "\u0e40\u0e1e\u0e0a\u0e23\u0e1a\u0e38\u0e23\u0e35", "central"),
    ("77", "Prachuap Khiri Khan", "\u0e1b\u0e23\u0e30\u0e08\u0e27\u0e1a\u0e04\u0e35\u0e23\u0e35\u0e02\u0e31\u0e19\u0e18\u0e4c", "central"),
    ("80", "Nakhon Si Thammarat", "\u0e19\u0e04\u0e23\u0e28\u0e23\u0e35\u0e18\u0e23\u0e23\u0e21\u0e23\u0e32\u0e0a", "south"),
    ("81", "Krabi", "\u0e01\u0e23\u0e30\u0e1a\u0e35\u0e48", "south"),
    ("82", "Phangnga", "\u0e1e\u0e31\u0e07\u0e07\u0e32", "south"),
    ("83", "Phuket", "\u0e20\u0e39\u0e40\u0e01\u0e47\u0e15", "south"),
    ("84", "Surat Thani", "\u0e2a\u0e38\u0e23\u0e32\u0e29\u0e0e\u0e23\u0e4c\u0e18\u0e32\u0e19\u0e35", "south"),
    ("85", "Ranong", "\u0e23\u0e30\u0e19\u0e2d\u0e07", "south"),
    ("86", "Chumphon", "\u0e0a\u0e38\u0e21\u0e1e\u0e23", "south"),
    ("90", "Songkhla", "\u0e2a\u0e07\u0e02\u0e25\u0e32", "south"),
    ("91", "Satun", "\u0e2a\u0e15\u0e39\u0e25", "south"),
    ("92", "Trang", "\u0e15\u0e23\u0e31\u0e07", "south"),
    ("93", "Phatthalung", "\u0e1e\u0e31\u0e17\u0e25\u0e38\u0e07", "south"),
    ("94", "Pattani", "\u0e1b\u0e31\u0e15\u0e15\u0e32\u0e19\u0e35", "south"),
    ("95", "Yala", "\u0e22\u0e30\u0e25\u0e32", "south"),
    ("96", "Narathiwat", "\u0e19\u0e23\u0e32\u0e18\u0e34\u0e27\u0e32\u0e2a", "south"),
]
PROVINCE_NAME = {c: en for c, en, _, _ in PROVINCES}
PROVINCE_NAME_TH = {c: th for c, _, th, _ in PROVINCES}
REGION = {c: reg for c, _, _, reg in PROVINCES}
BANGKOK = "10"
# Short and other names that sources use for a province (DLT sheet names, the Bangkok and Ayutthaya short forms).
ALIASES = {
    "\u0e01\u0e17\u0e21.": "10", "\u0e2a\u0e48\u0e27\u0e19\u0e01\u0e25\u0e32\u0e07": "10",
    "\u0e01\u0e23\u0e38\u0e07\u0e40\u0e17\u0e1e\u0e2f": "10", "bangkokmetropolis": "10", "krungthepmahanakhon": "10",
    "\u0e2d\u0e22\u0e38\u0e18\u0e22\u0e32": "14", "ayutthaya": "14", "phranakhonsiayudhya": "14",
    "\u0e2a\u0e38\u0e23\u0e32\u0e29\u0e2f": "84", "\u0e19\u0e04\u0e23\u0e28\u0e23\u0e35\u0e2f": "80",
    "lopburi": "16", "buriram": "31", "chonburi": "20", "prachinburi": "25", "singburi": "17", "suphanburi": "72",
    "sisaket": "33", "phangnga": "82", "phang nga": "82", "chainat": "18", "nongbualamphu": "39",
    "trad": "23", "\u0e1b\u0e23\u0e30\u0e08\u0e27\u0e1a\u0e28\u0e34\u0e23\u0e35\u0e02\u0e31\u0e19\u0e18\u0e4c": "77",
    "\u0e28\u0e23\u0e35\u0e29\u0e30\u0e40\u0e01\u0e29": "33",
    "\u0e2a\u0e38\u0e23\u0e32\u0e29\u0e0f\u0e23\u0e4c\u0e18\u0e32\u0e19\u0e35": "84", "burirum": "31", "nongbualumphu": "39", "samutprakarn": "11", "kamphaengphet": "62",
}


def fold(name: str) -> str:
    """A matching key: lower case, no marks, no spaces or punctuation, no unit words ("Changwat", "Province",
    the Thai prefixes "\u0e08\u0e31\u0e07\u0e2b\u0e27\u0e31\u0e14", "\u0e2d\u0e33\u0e40\u0e20\u0e2d", "\u0e40\u0e02\u0e15")."""
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch) or "\u0e00" <= ch <= "\u0e7f").lower()
    s = re.sub(r"^(changwat|amphoe|khet|province of)\s+", "", s.strip())
    s = re.sub(r"\s+(province|district)$", "", s)
    for pre in ("\u0e08\u0e31\u0e07\u0e2b\u0e27\u0e31\u0e14", "\u0e2d\u0e33\u0e40\u0e20\u0e2d", "\u0e40\u0e02\u0e15",
                "\u0e01\u0e34\u0e48\u0e07\u0e2d\u0e33\u0e40\u0e20\u0e2d"):
        if s.startswith(pre):
            s = s[len(pre):]
    return re.sub(r"[^0-9a-z\u0e00-\u0e7f]", "", s)


_BY_KEY: dict[str, str] = {}


def province_code(name: str) -> str | None:
    """The two-digit code of a province from its English or Thai name (or a known short form), else None."""
    if not _BY_KEY:
        for c, en, th, _ in PROVINCES:
            _BY_KEY[fold(en)] = c
            _BY_KEY[fold(th)] = c
        for k, c in ALIASES.items():
            _BY_KEY[fold(k)] = c
    s = (name or "").strip()
    return ALIASES.get(s) or _BY_KEY.get(fold(s))
