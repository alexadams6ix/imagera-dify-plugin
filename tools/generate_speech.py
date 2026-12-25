from media import tool


class GenerateSpeechTool(tool.ApiTool):
    jobs = ("text-to-speech",)

    def answer(self, given: tool.Given) -> tool.Messages:
        yield from self.run(*self.prepare(given, "text", "voice"), given)
