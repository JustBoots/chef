# Chef

Chef is a custom programming language and terminal environment written in Python.

## Features

- Variables, expressions and built-in data types
- Functions, closures and decorators
- Lists, dictionaries, sets and generators
- Classes, inheritance and interfaces
- Generics and type annotations
- Pattern matching
- Exception handling
- Asynchronous programming
- Concurrency and threading
- Custom commands and optional Python plugins

## Installation

### Requirements
- Python 3
- Git
- Windows (for the bundled installer)

### Windows

Run `Install-Chef.bat` and follow the instructions.

### Manual installation

```bash
git clone https://github.com/JustBoots/chef.git
cd chef
python install.py
python chef.py
```

Strongly recommend running `Install.bat` to gain access to running `.chef` files, and creating shortcuts.

## Custom Commands

Chef supports custom `.chef` commands.

- `ChefCommands/Base` contains built-in commands.
- `ChefCommands/Custom` contains user-created commands.
- `ChefPlugins` contains Python extensions.

## Built-in commands

Built-in terminal commands are implemented as individual `.chef` scripts in `ChefCommands/Base`. User commands belong in `ChefCommands/Custom`, while optional Python extensions belong in `ChefPlugins`.

## Standard library

Chef provides importable runtime modules:

- `fs` — file and directory operations.
- `process` — execute programs without implicit shell interpretation.
- `env` — read and modify environment variables.
- `os` — platform information, paths and working-directory control.
- `time` — timestamps, clocks, formatting and delays.
- `net` — DNS lookups, TCP port checks and URL parsing.
- `math` — mathematical functions, constants, interpolation and range mapping.
- `strings` — common text transformations, searching, splitting and formatting.
- `collections` — list helpers, grouping, chunking, flattening and frequency counts.
- `json` — parse, serialize, and read/write JSON files.
- `random` — random numbers, choices, sampling, shuffling and probability checks.
- `csv` — parse, serialize, and read/write CSV data.
- `path` — portable path joining, inspection and resolution.
- `encoding` — Base64, hexadecimal, UTF-8 and URL encoding/decoding.

Example:

```chef
import fs
import process
import env

env.set("BUILD_MODE", "release")
fs.write_text("build.txt", "Build started")

result = process.run("python", ["build.py"])

if result.exit_code == 0
    print "Build successful!"
else
    print result.stderr
endif
```

Relative filesystem paths are resolved from the executing script's directory. Use `os.chdir(path)` when a script intentionally needs to change its working directory.

Example utility code:

```chef
import math
import strings
import collections
import json

words = strings.split("Chef makes scripting fun", " ")
print collections.unique(words)
print math.clamp(125, 0, 100)

data = {"language": "Chef", "features": words}
json.write("about.json", data)
```

## Imports and project layout

Chef scripts resolve relative `.chef` imports from the directory containing the importing script.

Legacy imports remain available and copy module values/functions into the current scope:

```chef
import "helpers"
```

Use an alias to import a module into an isolated namespace. Only public names (those not beginning with `_`) are exposed:

```chef
import "helpers" as helpers
print helpers.format_name("Chef")
```

Packages use a directory with an `__init__.chef` file. Dotted names resolve to package submodules:

```text
project/
  main.chef
  helpers/
    __init__.chef
    strings.chef
```

```chef
import "helpers" as helpers
import "helpers.strings" as strings
```

Aliased modules are cached by resolved file path. Circular imports receive the in-progress module namespace, which is populated as the module finishes executing. This permits mutually-referencing modules when they do not access each other's not-yet-defined exports during initialization.

Python plugins are searched relative to the executing script, its `ChefPlugins` folder, and the configured project plugin directory. A plugin can import helper Python modules located beside it.

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## Contributing

Contributions, bug reports and suggestions are welcome. Feel free to fork the project and modify it.

I'd love to see what people can do with this!

### Q&A's:
Q: did you use generative AI in this project?
A: yep, although about 90% of the project was made by me, all examples and documentation are all AI Generated.

Q: was this readme.md AI generated?
A: yeah, get over it im too lazy


## License

Chef is distributed under the MIT License. See [LICENSE](LICENSE).
