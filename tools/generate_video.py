from media import tool


class GenerateVideoTool(tool.ApiTool):
    jobs = ("text-to-video", "image-to-video")

    def answer(self, given: tool.Given) -> tool.Messages:
        jobs = ("image-to-video",) if given.get("files") else ("text-to-video",)
        yield from self.run(*self.prepare(given, "prompt", "duration", "resolution", "aspect_ratio", jobs=jobs), given)
