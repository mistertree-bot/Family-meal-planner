import streamlit as st
import pandas as pd
from db import init_db, using_postgres
from repo import add_recipe, update_recipe, delete_recipe, list_recipes, get_recipe, upsert_pantry, get_pantry, clear_pantry, get_latest_meal_plan
from models import Recipe, Ingredient
from planner import plan_week, groceries_for_meals, DAYS
from auth import check_password

st.set_page_config(page_title="Family Meal Planner", layout="wide")

# --- Shared login ---
if "authed" not in st.session_state:
    st.session_state.authed = False

if not st.session_state.authed:
    st.title("Family Meal Planner")
    st.caption("Enter the household password to continue.")
    pw = st.text_input("Household password", type="password")
    if st.button("Sign in", type="primary"):
        if check_password(pw):
            st.session_state.authed = True
            st.rerun()
        else:
            st.error("Incorrect password.")
    st.stop()

# --- App ---
init_db()

st.title("Family Meal Planner")
st.caption("Breakfast + Lunch + Dinner • Lunchbox-friendly lunches • Shared groceries")

if using_postgres():
    st.success("Connected to Postgres (shared database).")
else:
    st.warning("Using local SQLite (single device). For family shared access, set DATABASE_URL to Supabase Postgres.")

tab1, tab2, tab3 = st.tabs(["Recipes", "Meal Plan", "Pantry"])

def recipe_form(existing=None):
    r = existing or {}
    name = st.text_input("Recipe name", value=r.get("name",""))
    servings = st.number_input("Servings", min_value=1, max_value=20, value=int(r.get("servings") or 4))
    cuisine = st.text_input("Cuisine", value=r.get("cuisine",""))
    protein = st.selectbox(
        "Protein",
        ["chicken","beef","pork","fish","veg","eggs","other"],
        index=["chicken","beef","pork","fish","veg","eggs","other"].index((r.get("protein") or "other").lower())
    )
    prep = st.number_input("Prep minutes", min_value=0, max_value=300, value=int(r.get("prep_minutes") or 0))
    tags = st.text_input("Tags (comma separated). Use 'soup' to exclude from lunch plans.", value=r.get("tags",""))
    notes = st.text_area("Notes", value=r.get("notes",""), height=80)

    st.markdown("#### Eligible meals")
    c1, c2, c3, c4 = st.columns([1,1,1,1])
    with c1:
        breakfast_ok = st.checkbox("Breakfast", value=bool(r.get("breakfast_ok", False)))
    with c2:
        lunch_ok = st.checkbox("Lunch", value=bool(r.get("lunch_ok", False)))
    with c3:
        dinner_ok = st.checkbox("Dinner", value=bool(r.get("dinner_ok", True)))
    with c4:
        lunchbox_ok = st.checkbox("Lunchbox-friendly", value=bool(r.get("lunchbox_ok", False)))

    st.markdown("#### Ingredients")
    ing_rows = r.get("ingredients") or []
    df = pd.DataFrame(ing_rows) if ing_rows else pd.DataFrame(columns=["ingredient","qty","unit","category","optional"])
    df = st.data_editor(
        df,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "ingredient": st.column_config.TextColumn(required=True),
            "qty": st.column_config.NumberColumn(required=False),
            "unit": st.column_config.TextColumn(required=False),
            "category": st.column_config.SelectboxColumn(options=["Produce","Meat/Fish","Dairy","Pantry","Frozen","Bakery","Other"], required=False),
            "optional": st.column_config.CheckboxColumn(required=False),
        },
    )

    ingredients = []
    for _, row in df.iterrows():
        ing = str(row.get("ingredient") or "").strip()
        if not ing:
            continue
        ingredients.append(
            Ingredient(
                ingredient=ing,
                qty=float(row["qty"]) if row.get("qty") not in (None, "", float("nan")) and pd.notna(row.get("qty")) else None,
                unit=str(row.get("unit") or "").strip() or None,
                category=str(row.get("category") or "Pantry"),
                optional=bool(row.get("optional") or False),
            )
        )

    return Recipe(
        name=name,
        servings=int(servings),
        notes=notes,
        tags=[t.strip() for t in tags.split(",") if t.strip()],
        cuisine=cuisine,
        protein=protein,
        prep_minutes=int(prep) if prep else None,
        ingredients=ingredients,
        breakfast_ok=bool(breakfast_ok),
        lunch_ok=bool(lunch_ok),
        dinner_ok=bool(dinner_ok),
        lunchbox_ok=bool(lunchbox_ok),
    )

with tab1:
    left, right = st.columns([1, 1])

    with left:
        st.subheader("Your recipes")
        recs = list_recipes()
        if recs:
            df = pd.DataFrame(recs)[["id","name","cuisine","protein","prep_minutes","tags","breakfast_ok","lunch_ok","dinner_ok","lunchbox_ok"]]
            st.dataframe(df, use_container_width=True, hide_index=True)
            selected = st.selectbox(
                "Select a recipe to edit",
                options=[None] + [r["id"] for r in recs],
                format_func=lambda x: "—" if x is None else next(rr["name"] for rr in recs if rr["id"]==x)
            )
        else:
            st.info("No recipes yet. Add your first recipe on the right.")
            selected = None

        if selected is not None:
            if st.button("Delete selected recipe", type="secondary"):
                delete_recipe(int(selected))
                st.success("Deleted.")
                st.rerun()

    with right:
        st.subheader("Add / edit recipe")
        if selected is not None:
            existing = get_recipe(int(selected))
            recipe = recipe_form(existing=existing)
            if st.button("Save changes", type="primary"):
                update_recipe(int(selected), recipe)
                st.success("Saved.")
                st.rerun()
        else:
            recipe = recipe_form(existing=None)
            if st.button("Add recipe", type="primary"):
                add_recipe(recipe)
                st.success("Added.")
                st.rerun()

with tab2:
    st.subheader("Generate weekly plan")
    colA, colB = st.columns([1,1])
    with colA:
        seed = st.number_input("Optional seed (same seed = same plan)", value=0, min_value=0, max_value=999999)
        if st.button("Generate plan", type="primary"):
            try:
                week_start, meals, meta = plan_week(seed=int(seed) if seed else None)
                st.success(f"Created meal plan for week starting {week_start} (id={meta['meal_plan_id']}).")
            except Exception as e:
                st.error(str(e))

        latest = get_latest_meal_plan()
        if latest:
            st.markdown(f"#### Latest plan (week starting **{latest['meal_plan']['week_start']}**)")
            for i in range(7):
                b = latest["meals"]["breakfast"][i]["name"]
                l = latest["meals"]["lunch"][i]["name"]
                d = latest["meals"]["dinner"][i]["name"]
                st.write(f"**{DAYS[i]}** — **B:** {b}  |  **L:** {l}  |  **D:** {d}")
        else:
            st.info("No plan yet. Generate one.")

    with colB:
        st.subheader("Grocery list (all meals)")
        latest = get_latest_meal_plan()
        if latest:
            meals = {k: [x["id"] for x in v] for k, v in latest["meals"].items()}
            items = groceries_for_meals(meals)
            df = pd.DataFrame(items)
            if not df.empty:
                df2 = df[["category","ingredient","qty_display","recipes"]].copy()
                df2["recipes"] = df2["recipes"].apply(lambda x: ", ".join(x) if isinstance(x, list) else "")
                st.dataframe(df2, use_container_width=True, hide_index=True)
                st.download_button(
                    "Download grocery list (CSV)",
                    data=df2.to_csv(index=False).encode("utf-8"),
                    file_name="grocery_list.csv",
                    mime="text/csv",
                )
            else:
                st.info("Nothing to buy (pantry covers everything).")

with tab3:
    st.subheader("Pantry (excluded from grocery list)")
    pantry = get_pantry()
    st.write("Anything you put here will be excluded from the grocery list (staples, spices, etc.).")

    new_items = st.text_area("Add pantry items (one per line)", value="")
    c1, c2, c3 = st.columns([1,1,1])
    with c1:
        if st.button("Add to pantry", type="primary"):
            upsert_pantry([x for x in new_items.splitlines()])
            st.success("Added.")
            st.rerun()
    with c2:
        if st.button("Clear pantry", type="secondary"):
            clear_pantry()
            st.success("Cleared.")
            st.rerun()
    with c3:
        st.write("")

    if pantry:
        st.markdown("#### Current pantry items")
        st.dataframe(pd.DataFrame({"ingredient": pantry}), use_container_width=True, hide_index=True)
    else:
        st.info("Pantry is empty.")
