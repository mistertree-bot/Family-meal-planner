import datetime as dt
import random
from typing import List, Dict, Tuple
from collections import Counter
from repo import list_recipes, get_ingredients_for_recipe_ids, get_pantry, save_meal_plan
from models import has_tag

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MEALS = ["breakfast", "lunch", "dinner"]

def week_monday(date: dt.date) -> dt.date:
    return date - dt.timedelta(days=date.weekday())

def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / max(1, len(a | b))

def build_feature_sets(recipes: List[dict]) -> Dict[int, Dict]:
    ids = [r["id"] for r in recipes]
    ing_rows = get_ingredients_for_recipe_ids(ids) if ids else []
    by_recipe = {rid: set() for rid in ids}
    for row in ing_rows:
        by_recipe[row["recipe_id"]].add(row["ingredient"])
    feats = {}
    for r in recipes:
        feats[int(r["id"])] = {
            "protein": (r.get("protein") or "other").lower(),
            "cuisine": (r.get("cuisine") or "").strip().lower(),
            "tags_csv": (r.get("tags") or ""),
            "ings": by_recipe.get(int(r["id"]), set()),
            "prep": r.get("prep_minutes") or 9999,
            "name": r["name"],
            "breakfast_ok": bool(r.get("breakfast_ok")),
            "lunch_ok": bool(r.get("lunch_ok")),
            "dinner_ok": bool(r.get("dinner_ok")),
            "lunchbox_ok": bool(r.get("lunchbox_ok")),
        }
    return feats

def variety_penalty(seq_ids: List[int], feats: Dict[int, Dict], meal_type: str) -> float:
    prot = [feats[i]["protein"] for i in seq_ids]
    cuis = [feats[i]["cuisine"] for i in seq_ids]

    dup = len(seq_ids) - len(set(seq_ids))

    def rep_penalty(seq):
        c = Counter([s for s in seq if s])
        return sum(max(0, v-2) for v in c.values())

    if meal_type == "breakfast":
        return 0.75 * dup + 0.5 * rep_penalty(prot)
    if meal_type == "lunch":
        return 2.0 * dup + 1.0 * rep_penalty(prot) + 0.75 * rep_penalty(cuis)

    # dinner
    streak = 0
    p = 5.0 * dup + 1.5 * rep_penalty(prot) + 1.0 * rep_penalty(cuis)
    for i in range(1, len(prot)):
        if prot[i] and prot[i] == prot[i-1]:
            streak += 1
            if streak >= 2:
                p += 2.0
        else:
            streak = 0
    return p

def grocery_efficiency_score(all_ids: List[int], feats: Dict[int, Dict]) -> float:
    ing_sets = [feats[i]["ings"] for i in all_ids]
    if not ing_sets:
        return 0.0
    s = 0.0
    n = 0
    for i in range(len(ing_sets)):
        for j in range(i+1, len(ing_sets)):
            s += jaccard(ing_sets[i], ing_sets[j])
            n += 1
    return s / max(1, n)

def eligible_ids(feats: Dict[int, Dict], meal_type: str) -> List[int]:
    ids = []
    for rid, f in feats.items():
        if meal_type == "breakfast" and f["breakfast_ok"]:
            ids.append(rid)
        elif meal_type == "lunch" and f["lunch_ok"]:
            if f["lunchbox_ok"] and not has_tag(f["tags_csv"], "soup"):
                ids.append(rid)
        elif meal_type == "dinner" and f["dinner_ok"]:
            ids.append(rid)
    return ids

def plan_week(seed: int | None = None) -> Tuple[str, Dict[str, List[int]], Dict]:
    recipes = list_recipes()
    if not recipes:
        raise ValueError("Add recipes first.")
    feats = build_feature_sets(recipes)
    rng = random.Random(seed)

    pools = {m: eligible_ids(feats, m) for m in MEALS}
    if len(pools["dinner"]) < 7:
        raise ValueError("Need at least 7 dinner-eligible recipes.")
    if len(pools["lunch"]) < 7:
        raise ValueError("Need at least 7 lunch-eligible recipes that are lunchbox-friendly and not tagged 'soup'.")
    if len(pools["breakfast"]) < 3:
        raise ValueError("Need at least 3 breakfast-eligible recipes (repeats allowed).")

    def pick_breakfast():
        ids = pools["breakfast"]
        weights = []
        for rid in ids:
            prep = feats[rid]["prep"]
            w = 1.0
            if prep <= 10:
                w += 0.8
            if prep <= 5:
                w += 0.5
            weights.append(w)
        return [rng.choices(ids, weights=weights, k=1)[0] for _ in range(7)]

    def pick_lunch():
        return rng.sample(pools["lunch"], 7)

    def pick_dinner():
        return rng.sample(pools["dinner"], 7)

    def objective(b, l, d):
        vp = (
            variety_penalty(b, feats, "breakfast")
            + variety_penalty(l, feats, "lunch")
            + variety_penalty(d, feats, "dinner")
        )
        ge = grocery_efficiency_score(b + l + d, feats)
        return vp - 1.10 * ge

    best = None
    best_score = 1e18

    for _ in range(150):
        b = pick_breakfast()
        l = pick_lunch()
        d = pick_dinner()

        for _ in range(600):
            which = rng.choice(["lunch", "dinner"])
            if which == "lunch":
                i = rng.randrange(7)
                cand_id = rng.choice(pools["lunch"])
                if cand_id in l:
                    continue
                l2 = l[:]
                l2[i] = cand_id
                if objective(b, l2, d) < objective(b, l, d):
                    l = l2
            else:
                i = rng.randrange(7)
                cand_id = rng.choice(pools["dinner"])
                if cand_id in d:
                    continue
                d2 = d[:]
                d2[i] = cand_id
                if objective(b, l, d2) < objective(b, l, d):
                    d = d2

        sc = objective(b, l, d)
        if sc < best_score:
            best_score = sc
            best = {"breakfast": b, "lunch": l, "dinner": d}

    monday = week_monday(dt.date.today()).isoformat()
    mp_id = save_meal_plan(monday, best)
    meta = {"meal_plan_id": mp_id, "objective_score": float(best_score)}
    return monday, best, meta

def groceries_for_meals(meals: Dict[str, List[int]]) -> List[dict]:
    all_ids = []
    for ids in meals.values():
        all_ids.extend(ids)
    counts = Counter(all_ids)

    unique_ids = list(counts.keys())
    rows = get_ingredients_for_recipe_ids(unique_ids)
    pantry = set(get_pantry())

    agg = {}
    for r in rows:
        rid = int(r["recipe_id"])
        mult = counts.get(rid, 1)

        ing = r["ingredient"].strip().lower()
        if ing in pantry:
            continue

        key = (ing, (r.get("unit") or "").strip().lower() or None, (r.get("category") or "Pantry").strip())
        if key not in agg:
            agg[key] = {"ingredient": ing, "unit": key[1], "category": key[2], "qty": 0.0, "qty_unknown": False, "recipes": set()}
        if r.get("qty") is None:
            agg[key]["qty_unknown"] = True
        else:
            try:
                agg[key]["qty"] += float(r["qty"]) * mult
            except Exception:
                agg[key]["qty_unknown"] = True
        agg[key]["recipes"].add(r.get("recipe_name") or "")

    out = []
    for v in agg.values():
        v["recipes"] = sorted([x for x in v["recipes"] if x])
        if v["qty_unknown"]:
            v["qty_display"] = "as needed"
        else:
            q = v["qty"]
            if abs(q - round(q)) < 1e-9:
                q = int(round(q))
            v["qty_display"] = f"{q} {v['unit']}".strip() if v["unit"] else str(q)
        out.append(v)

    out.sort(key=lambda x: (x["category"], x["ingredient"]))
    return out
