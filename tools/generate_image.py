from media import tool


class GenerateImageTool(tool.ApiTool):
    jobs = ("text-to-image",)

    def answer(self, given: tool.Given) -> tool.Messages:
        yield from self.run(*self.prepare(given, "prompt", "aspect_ratio"), given)
