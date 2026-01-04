from dataclasses import dataclass
from typing import Optional, List

@dataclass
class Ingredient:
    ingredient: str
    qty: Optional[float] = None
    unit: Optional[str] = None
    category: str = "Pantry"
    optional: bool = False

@dataclass
class Recipe:
    name: str
    servings: int = 4
    notes: str = ""
    tags: List[str] = None
    cuisine: str = ""
    protein: str = "other"
    prep_minutes: Optional[int] = None
    ingredients: List[Ingredient] = None

    breakfast_ok: bool = False
    lunch_ok: bool = False
    dinner_ok: bool = True
    lunchbox_ok: bool = False

def tags_to_str(tags: List[str]) -> str:
    return ",".join([t.strip().lower() for t in (tags or []) if t.strip()])

def str_to_tags(s: str) -> List[str]:
    if not s:
        return []
    return [t.strip() for t in s.split(",") if t.strip()]

def has_tag(tags_csv: str, tag: str) -> bool:
    if not tags_csv:
        return False
    tag = tag.strip().lower()
    return any(t.strip().lower() == tag for t in tags_csv.split(",") if t.strip())
