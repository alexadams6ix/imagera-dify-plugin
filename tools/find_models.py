from typing import Any

from media import catalog, inputs, tool

#: Enough to choose from, short enough for an agent to read.
MOST_SHOWN = 20


class FindModelsTool(tool.ApiTool):
    def answer(self, given: tool.Given) -> tool.Messages:
        models = catalog.list_models(self.client)
        query = str(given.get("query") or "").strip().lower()
        if any(m["id"] == query for m in models):
            yield from self._one(self.client.models.get(query))
            return
        found = [
            m
            for m in models
            if given.get("kind") in (None, "", m["output_type"])
            and all(word in f"{m['id']} {m['name']} {m['description']} {' '.join(m['capabilities'])}".lower() for word in query.split())
        ]
        priced = catalog.by_price(found)
        shown = [*priced, *(m for m in found if m not in priced)][:MOST_SHOWN]
        more = f"; these are the {MOST_SHOWN} with the lowest starting price" if len(found) > MOST_SHOWN else ""
        yield from self.say(f"{len(found)} model{'' if len(found) == 1 else 's'} found{more}.", models=[_row(m) for m in shown])

    def _one(self, model: catalog.Model) -> tool.Messages:
        schema = model["input_schema"]
        settings = inputs.settings_of(schema)
        row = {**_row(model), "required": schema.get("required", []), "settings": settings}
        yield from self.say(f"{model['name']} takes: {', '.join(sorted(settings))}.", models=[row])


def _row(model: catalog.Model) -> dict[str, Any]:
    row = {
        "id": model["id"],
        "name": model["name"],
        "description": model["description"],
        "makes": model["output_type"],
        "jobs": model["capabilities"],
        "from_usd": catalog.lowest_usd(model),
    }
    return {name: value for name, value in row.items() if value is not None}
