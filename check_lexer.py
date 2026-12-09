from parser import Parser

program = Parser.from_source(
    'import plugin "math_tools"'
).parse()

node = program.statements[0]

print("Target:", repr(node.target))
print("Is plugin:", node.is_plugin)