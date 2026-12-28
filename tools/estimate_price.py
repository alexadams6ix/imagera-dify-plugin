from media import catalog, tool


class EstimatePriceTool(tool.ApiTool):
    def answer(self, given: tool.Given) -> tool.Messages:
        model, body = self.prepare(given, "prompt")
        price = self.client.pricing.estimate(model["id"], body)
        usd, most = float(price["usd"]), catalog.most_usd(price)
        text = f"{model['name']} would cost {catalog.dollars(usd)}"
        text += f", or up to {catalog.dollars(most)} if a backup server finishes it." if most > usd else "."
        yield from self.say(f"{text} Nothing was run.", model=model["id"], price_usd=usd, most_usd=most)
