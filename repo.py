import datetime as dt
from typing import List, Optional, Dict
from db import connect, init_db, using_postgres, fetchall_dict
from models import Recipe, Ingredient, tags_to_str, str_to_tags

def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

def add_recipe(recipe: Recipe) -> int:
    init_db()
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    '''
                    INSERT INTO recipes (name, servings, notes, tags, cuisine, protein, prep_minutes,
                                        breakfast_ok, lunch_ok, dinner_ok, lunchbox_ok)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    RETURNING id
                    ''',
                    (
                        recipe.name.strip(),
                        int(recipe.servings),
                        recipe.notes or "",
                        tags_to_str(recipe.tags),
                        recipe.cuisine or "",
                        (recipe.protein or "other").lower(),
                        recipe.prep_minutes,
                        bool(recipe.breakfast_ok),
                        bool(recipe.lunch_ok),
                        bool(recipe.dinner_ok),
                        bool(recipe.lunchbox_ok),
                    ),
                )
                recipe_id = int(cur.fetchone()[0])
                for ing in (recipe.ingredients or []):
                    cur.execute(
                        '''
                        INSERT INTO recipe_ingredients (recipe_id, ingredient, qty, unit, category, optional)
                        VALUES (%s,%s,%s,%s,%s,%s)
                        ''',
                        (
                            recipe_id,
                            ing.ingredient.strip().lower(),
                            ing.qty,
                            (ing.unit or "").strip().lower() or None,
                            (ing.category or "Pantry").strip(),
                            bool(ing.optional),
                        ),
                    )
                return recipe_id
    else:
        with connect() as con:
            cur = con.execute(
                '''
                INSERT INTO recipes (name, servings, notes, tags, cuisine, protein, prep_minutes, created_at,
                                    breakfast_ok, lunch_ok, dinner_ok, lunchbox_ok)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    recipe.name.strip(),
                    int(recipe.servings),
                    recipe.notes or "",
                    tags_to_str(recipe.tags),
                    recipe.cuisine or "",
                    (recipe.protein or "other").lower(),
                    recipe.prep_minutes,
                    now_iso(),
                    1 if recipe.breakfast_ok else 0,
                    1 if recipe.lunch_ok else 0,
                    1 if recipe.dinner_ok else 0,
                    1 if recipe.lunchbox_ok else 0,
                ),
            )
            recipe_id = cur.lastrowid
            for ing in (recipe.ingredients or []):
                con.execute(
                    '''
                    INSERT INTO recipe_ingredients (recipe_id, ingredient, qty, unit, category, optional)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ''',
                    (
                        recipe_id,
                        ing.ingredient.strip().lower(),
                        ing.qty,
                        (ing.unit or "").strip().lower() or None,
                        (ing.category or "Pantry").strip(),
                        1 if ing.optional else 0,
                    ),
                )
            return int(recipe_id)

def update_recipe(recipe_id: int, recipe: Recipe):
    init_db()
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    '''
                    UPDATE recipes
                       SET name=%s, servings=%s, notes=%s, tags=%s, cuisine=%s, protein=%s, prep_minutes=%s,
                           breakfast_ok=%s, lunch_ok=%s, dinner_ok=%s, lunchbox_ok=%s
                     WHERE id=%s
                    ''',
                    (
                        recipe.name.strip(),
                        int(recipe.servings),
                        recipe.notes or "",
                        tags_to_str(recipe.tags),
                        recipe.cuisine or "",
                        (recipe.protein or "other").lower(),
                        recipe.prep_minutes,
                        bool(recipe.breakfast_ok),
                        bool(recipe.lunch_ok),
                        bool(recipe.dinner_ok),
                        bool(recipe.lunchbox_ok),
                        int(recipe_id),
                    ),
                )
                cur.execute("DELETE FROM recipe_ingredients WHERE recipe_id=%s", (int(recipe_id),))
                for ing in (recipe.ingredients or []):
                    cur.execute(
                        '''
                        INSERT INTO recipe_ingredients (recipe_id, ingredient, qty, unit, category, optional)
                        VALUES (%s,%s,%s,%s,%s,%s)
                        ''',
                        (
                            int(recipe_id),
                            ing.ingredient.strip().lower(),
                            ing.qty,
                            (ing.unit or "").strip().lower() or None,
                            (ing.category or "Pantry").strip(),
                            bool(ing.optional),
                        ),
                    )
    else:
        with connect() as con:
            con.execute(
                '''
                UPDATE recipes
                   SET name=?, servings=?, notes=?, tags=?, cuisine=?, protein=?, prep_minutes=?,
                       breakfast_ok=?, lunch_ok=?, dinner_ok=?, lunchbox_ok=?
                 WHERE id=?
                ''',
                (
                    recipe.name.strip(),
                    int(recipe.servings),
                    recipe.notes or "",
                    tags_to_str(recipe.tags),
                    recipe.cuisine or "",
                    (recipe.protein or "other").lower(),
                    recipe.prep_minutes,
                    1 if recipe.breakfast_ok else 0,
                    1 if recipe.lunch_ok else 0,
                    1 if recipe.dinner_ok else 0,
                    1 if recipe.lunchbox_ok else 0,
                    int(recipe_id),
                ),
            )
            con.execute("DELETE FROM recipe_ingredients WHERE recipe_id=?", (int(recipe_id),))
            for ing in (recipe.ingredients or []):
                con.execute(
                    '''
                    INSERT INTO recipe_ingredients (recipe_id, ingredient, qty, unit, category, optional)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ''',
                    (
                        int(recipe_id),
                        ing.ingredient.strip().lower(),
                        ing.qty,
                        (ing.unit or "").strip().lower() or None,
                        (ing.category or "Pantry").strip(),
                        1 if ing.optional else 0,
                    ),
                )

def delete_recipe(recipe_id: int):
    init_db()
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                cur.execute("DELETE FROM recipes WHERE id=%s", (int(recipe_id),))
    else:
        with connect() as con:
            con.execute("DELETE FROM recipes WHERE id=?", (int(recipe_id),))

def list_recipes() -> List[dict]:
    init_db()
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                cur.execute("SELECT * FROM recipes ORDER BY name")
                return fetchall_dict(cur)
    else:
        with connect() as con:
            rows = con.execute("SELECT * FROM recipes ORDER BY name COLLATE NOCASE").fetchall()
            return [dict(r) for r in rows]

def get_recipe(recipe_id: int) -> dict:
    init_db()
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                cur.execute("SELECT * FROM recipes WHERE id=%s", (int(recipe_id),))
                row = cur.fetchone()
                if not row:
                    raise ValueError("Recipe not found")
                cols = [d[0] for d in cur.description]
                recipe = dict(zip(cols, row))
                cur.execute(
                    "SELECT ingredient, qty, unit, category, optional FROM recipe_ingredients WHERE recipe_id=%s ORDER BY category, ingredient",
                    (int(recipe_id),),
                )
                recipe["ingredients"] = fetchall_dict(cur)
                recipe["tags_list"] = str_to_tags(recipe.get("tags") or "")
                return recipe
    else:
        with connect() as con:
            r = con.execute("SELECT * FROM recipes WHERE id=?", (int(recipe_id),)).fetchone()
            if not r:
                raise ValueError("Recipe not found")
            recipe = dict(r)
            ings = con.execute(
                "SELECT ingredient, qty, unit, category, optional FROM recipe_ingredients WHERE recipe_id=? ORDER BY category, ingredient",
                (int(recipe_id),),
            ).fetchall()
            recipe["ingredients"] = [dict(i) for i in ings]
            recipe["tags_list"] = str_to_tags(recipe.get("tags") or "")
            return recipe

def upsert_pantry(items: List[str]):
    init_db()
    items = [i.strip().lower() for i in items if i.strip()]
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                for it in items:
                    cur.execute("INSERT INTO pantry (ingredient) VALUES (%s) ON CONFLICT (ingredient) DO NOTHING", (it,))
    else:
        with connect() as con:
            for it in items:
                con.execute("INSERT OR IGNORE INTO pantry (ingredient) VALUES (?)", (it,))

def get_pantry() -> List[str]:
    init_db()
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                cur.execute("SELECT ingredient FROM pantry ORDER BY ingredient")
                return [r[0] for r in cur.fetchall()]
    else:
        with connect() as con:
            rows = con.execute("SELECT ingredient FROM pantry ORDER BY ingredient").fetchall()
            return [r["ingredient"] for r in rows]

def clear_pantry():
    init_db()
    with connect() as con:
        if using_postgres():
            with con.cursor() as cur:
                cur.execute("DELETE FROM pantry")
        else:
            con.execute("DELETE FROM pantry")

def save_meal_plan(week_start: str, meals: Dict[str, List[int]]) -> int:
    init_db()
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                cur.execute("INSERT INTO meal_plans (week_start) VALUES (%s) RETURNING id", (week_start,))
                mp_id = int(cur.fetchone()[0])
                for meal_type, recipe_ids in meals.items():
                    for day_index, rid in enumerate(recipe_ids):
                        cur.execute(
                            "INSERT INTO meal_plan_entries (meal_plan_id, day_index, meal_type, recipe_id) VALUES (%s,%s,%s,%s)",
                            (mp_id, int(day_index), meal_type, int(rid)),
                        )
                return mp_id
    else:
        with connect() as con:
            cur = con.execute(
                "INSERT INTO meal_plans (week_start, created_at) VALUES (?, ?)",
                (week_start, now_iso()),
            )
            mp_id = cur.lastrowid
            for meal_type, recipe_ids in meals.items():
                for day_index, rid in enumerate(recipe_ids):
                    con.execute(
                        "INSERT INTO meal_plan_entries (meal_plan_id, day_index, meal_type, recipe_id) VALUES (?, ?, ?, ?)",
                        (int(mp_id), int(day_index), meal_type, int(rid)),
                    )
            return int(mp_id)

def get_latest_meal_plan() -> Optional[dict]:
    init_db()
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                cur.execute("SELECT * FROM meal_plans ORDER BY id DESC LIMIT 1")
                mp = cur.fetchone()
                if not mp:
                    return None
                mp_cols = [d[0] for d in cur.description]
                mpd = dict(zip(mp_cols, mp))
                cur.execute(
                    '''
                    SELECT e.day_index, e.meal_type, r.*
                      FROM meal_plan_entries e
                      JOIN recipes r ON r.id = e.recipe_id
                     WHERE e.meal_plan_id=%s
                     ORDER BY e.meal_type, e.day_index
                    ''',
                    (int(mpd["id"]),),
                )
                rows = fetchall_dict(cur)
                by_type = {"breakfast":[None]*7, "lunch":[None]*7, "dinner":[None]*7}
                for r in rows:
                    by_type[r["meal_type"]][r["day_index"]] = r
                return {"meal_plan": mpd, "meals": by_type}
    else:
        with connect() as con:
            mp = con.execute("SELECT * FROM meal_plans ORDER BY id DESC LIMIT 1").fetchone()
            if not mp:
                return None
            rows = con.execute(
                '''
                SELECT e.day_index, e.meal_type, r.*
                  FROM meal_plan_entries e
                  JOIN recipes r ON r.id = e.recipe_id
                 WHERE e.meal_plan_id=?
                 ORDER BY e.meal_type, e.day_index
                ''',
                (int(mp["id"]),),
            ).fetchall()
            by_type = {"breakfast":[None]*7, "lunch":[None]*7, "dinner":[None]*7}
            for r in rows:
                d = dict(r)
                by_type[d["meal_type"]][d["day_index"]] = d
            return {"meal_plan": dict(mp), "meals": by_type}

def get_ingredients_for_recipe_ids(recipe_ids: List[int]) -> List[dict]:
    if not recipe_ids:
        return []
    init_db()
    if using_postgres():
        with connect() as con:
            with con.cursor() as cur:
                cur.execute(
                    '''
                    SELECT ri.recipe_id, ri.ingredient, ri.qty, ri.unit, ri.category, ri.optional, r.name AS recipe_name
                      FROM recipe_ingredients ri
                      JOIN recipes r ON r.id = ri.recipe_id
                     WHERE ri.recipe_id = ANY(%s)
                    ''',
                    (recipe_ids,),
                )
                return fetchall_dict(cur)
    else:
        with connect() as con:
            qmarks = ",".join(["?"] * len(recipe_ids))
            rows = con.execute(
                f'''
                SELECT ri.recipe_id, ri.ingredient, ri.qty, ri.unit, ri.category, ri.optional, r.name AS recipe_name
                  FROM recipe_ingredients ri
                  JOIN recipes r ON r.id = ri.recipe_id
                 WHERE ri.recipe_id IN ({qmarks})
                ''',
                tuple(int(x) for x in recipe_ids),
            ).fetchall()
            return [dict(r) for r in rows]
