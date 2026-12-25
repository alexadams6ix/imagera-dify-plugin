from media import tool


class GetResultTool(tool.ApiTool):
    def answer(self, given: tool.Given) -> tool.Messages:
        yield from self.collect(str(given["request_id"]).strip(), given)
