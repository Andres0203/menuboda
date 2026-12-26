"""Catálogo de bebidas: se lee de catalog/cocktails.json al arrancar."""
import json
from pathlib import Path


def load_catalog(path: Path) -> dict:
    """Devuelve el catálogo con las referencias a ingredientes compartidos resueltas."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    shared = raw.get("shared_ingredients", {})
    cocktails = []
    seen = set()
    for cocktail in raw["cocktails"]:
        if cocktail["id"] in seen:
            raise ValueError(f"Cóctel repetido en el catálogo: {cocktail['id']}")
        seen.add(cocktail["id"])
        ingredients = []
        for item in cocktail["ingredients"]:
            if "ref" in item:
                if item["ref"] not in shared:
                    raise ValueError(f"Ingrediente compartido desconocido: {item['ref']}")
                item = shared[item["ref"]]
            ingredients.append(
                {"name": item["name"], "amount_ml": item.get("amount_ml"), "note": item.get("note")}
            )
        cocktails.append(
            {
                "id": cocktail["id"],
                "name": cocktail["name"],
                "flavor": cocktail["flavor"],
                "phrase": cocktail["phrase"],
                "phrase_provisional": cocktail.get("phrase_provisional", False),
                "image": cocktail.get("image"),
                "ingredients": ingredients,
            }
        )
    return {"glass": raw["glass"], "cocktails": cocktails}
