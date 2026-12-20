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
- Native Linux-inspired terminal commands for files, text, system inspection and networking\n- Defensive security and forensics utilities (hashing, integrity checks, TLS inspection, hex and strings)\n- Custom commands and optional Python plugins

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

## Native terminal commands\n\nChef includes a growing set of built-in commands implemented in its core runtime. See [Native Command Reference](documentation/native-commands.md) for usage, examples and safety notes. These commands do not require Python plugins or external packages.\n\n## Running Tests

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
