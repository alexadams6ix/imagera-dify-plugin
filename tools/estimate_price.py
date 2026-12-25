from media import catalog, tool


class EstimatePriceTool(tool.ApiTool):
    def answer(self, given: tool.Given) -> tool.Messages:
        model, body = self.prepare(given, "prompt")
        usd = float(self.client.pricing.estimate(model["id"], body)["usd"])
        yield from self.say(f"{model['name']} would cost {catalog.dollars(usd)}. Nothing was run.", model=model["id"], price_usd=usd)
