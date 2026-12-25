from media import tool


class RunModelTool(tool.ApiTool):
    """Any model of the API: upscalers, lip sync, sound effects, 3D and the rest."""

    def answer(self, given: tool.Given) -> tool.Messages:
        yield from self.run(*self.prepare(given, "prompt"), given)
