from media import tool


class GenerateMusicTool(tool.ApiTool):
    jobs = ("text-to-music",)

    def answer(self, given: tool.Given) -> tool.Messages:
        yield from self.run(*self.prepare(given, "prompt"), given)
