import jsonschema

from cs329z_hw1.types import ToolResult


class ToolRegistry:
    def __init__(self, tools):
        self.tools = {}

        for tool in tools:
            self.tools[tool.name] = tool

    def schemas(self):

        result = []

        for tool in self.tools.values():
            result.append(
                {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                }
            )

        return result

    def validate(self, name, args):
        if name not in self.tools:
            return ToolResult(status="unknown_tool", content="Tool not found")

        tool = self.tools[name]

        try:
            jsonschema.validate(instance=args, schema=tool.parameters)
        except jsonschema.ValidationError as e:
            return ToolResult(status="invalid_args", content=str(e))

        return None

    def execute(self, name, args):

        error = self.validate(name, args)

        if error is not None:
            return error

        tool = self.tools[name]

        try:
            result = tool.fn(**args)
            return ToolResult(status="ok", content=str(result))
        except Exception as e:
            return ToolResult(status="tool_error", content=str(e))
