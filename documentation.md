# Chef Language & Chef Terminal Documentation

**Official language and terminal reference**  
**Project:** [JustBoots/chef](https://github.com/JustBoots/chef)  
**Language files:** `.chef`  
**Runtime:** Chef Terminal  
**Extension language:** Python (`.py`)  
**Documentation revision:** December 2026

---

## Contents

1. [Introduction](#1-introduction)
2. [Installing and starting Chef](#2-installing-and-starting-chef)
3. [How Chef works](#3-how-chef-works)
4. [Your first Chef program](#4-your-first-chef-program)
5. [Language fundamentals](#5-language-fundamentals)
6. [Variables and data types](#6-variables-and-data-types)
7. [Expressions and operators](#7-expressions-and-operators)
8. [Output and input](#8-output-and-input)
9. [Conditions](#9-conditions)
10. [Loops](#10-loops)
11. [Functions and scope](#11-functions-and-scope)
12. [Lists, dictionaries and indexing](#12-lists-dictionaries-and-indexing)
13. [Imports and reusable files](#13-imports-and-reusable-files)
14. [Labels, jumps and execution control](#14-labels-jumps-and-execution-control)
15. [Commands and command composition](#15-commands-and-command-composition)
16. [Output redirection](#16-output-redirection)
17. [Filesystem functions](#17-filesystem-functions)
18. [Python plugins](#18-python-plugins)
19. [Using Chef Terminal](#19-using-chef-terminal)
20. [Built-in terminal commands](#20-built-in-terminal-commands)
21. [Creating custom terminal commands](#21-creating-custom-terminal-commands)
22. [Running scripts and passing arguments](#22-running-scripts-and-passing-arguments)
23. [Command-line options](#23-command-line-options)
24. [Errors, limits and troubleshooting](#24-errors-limits-and-troubleshooting)
25. [Complete example project](#25-complete-example-project)
26. [Language quick reference](#26-language-quick-reference)

---

# 1. Introduction

Chef is a lightweight programming language designed to work with **Chef Terminal**, a programmable command-line environment.

Chef combines two related ways of working:

- **Programming:** write `.chef` files containing variables, expressions, functions, conditions, loops, imports and other language features.
- **Terminal work:** navigate directories, inspect and manage files, run external programs, and create reusable commands.

A `.chef` file can be an ordinary script or, when placed in the command directory, a custom terminal command.

Python is not the language users normally write their Chef programs in. Python is used for optional runtime plugins that extend Chef.

## 1.1 What you can do with Chef

- Write and execute `.chef` scripts.
- Create variables and work with values.
- Perform calculations and comparisons.
- Read input and print output.
- Define and call functions, including recursive functions.
- Use conditional statements and loops.
- Store data in lists and dictionaries.
- Import other Chef files.
- Create labels and jump to them.
- Run terminal commands from Chef code.
- Capture command output and append it to files.
- Use built-in filesystem helper functions.
- Extend the runtime with Python plugins.
- Create custom terminal commands using `.chef` files.

## 1.2 A minimal program

```chef
print "Hello, world!"
```

Save this in a file named `hello.chef`, then run it using Chef Terminal.

---

# 2. Installing and starting Chef

The repository contains the Chef runtime and its supporting modules.

Repository: <https://github.com/JustBoots/chef>

## 2.1 Get the project

Clone the repository:

```bash
git clone https://github.com/JustBoots/chef.git
cd chef
```

Alternatively, download the repository from GitHub and extract it.

## 2.2 Requirements

Chef is implemented in Python. Install a compatible Python 3 version and ensure that `python` is available from your terminal.

Check your installation:

```powershell
python --version
```

If Windows does not recognise `python`, try:

```powershell
py --version
```

## 2.3 Start Chef Terminal

From the project directory:

```powershell
python chef.py
```

To display the version:

```powershell
python chef.py --version
```

The terminal should display a prompt similar to:

```text
Chef [C:\Projects\chef] >
```

The directory shown in the prompt is Chef's current working directory.

> **Note:** The repository's Python entry point is `chef.py`. If you are using a packaged Windows installer or executable distribution, launch the installed Chef Terminal application instead.

---

# 3. How Chef works

Chef is split into several parts. Understanding their roles makes it easier to use and extend the project.

| Component | Responsibility |
|---|---|
| `chef.py` | Application entry point and command-line argument handling. |
| `shell.py` | Interactive terminal, prompt, shell commands and script launching. |
| `lexer.py` | Converts source text into tokens. |
| `parser.py` | Parses tokens into executable language structures. |
| `ast_nodes.py` | Defines the structures used by the parser and interpreter. |
| `interpreter.py` | Executes Chef programs and evaluates expressions. |
| `environment.py` | Stores variables, functions and nested scopes. |
| `commands.py` | Loads and executes terminal commands. |
| `plugins.py` | Loads Python extensions. |

There are three main kinds of things users can write or install:

### 3.1 Chef scripts

A Chef script is a `.chef` file containing language statements:

```chef
let username = "Alex"
print "Welcome, {username}!"
```

### 3.2 Chef terminal commands

A terminal command is a `.chef` file stored in one of the command directories. Chef Terminal discovers these files and makes them available as commands.

```text
ChefCommands/
    Base/
    Custom/
```

- `Base/` contains the project's built-in command files.
- `Custom/` is intended for commands added by the user.

### 3.3 Python plugins

A plugin is a `.py` file stored in the configured plugin directory, normally:

```text
ChefPlugins/
```

Plugins extend the runtime. They are different from `.chef` scripts and terminal commands.

---

# 4. Your first Chef program

Create a new file called `hello.chef`:

```chef
print "Hello!"
print "Welcome to Chef."

let username = input("What is your name?")
print "Nice to meet you, {username}!"
```

Run it:

```powershell
python chef.py hello.chef
```

You should see the two messages, followed by a prompt asking for your name.

## 4.1 Statements and lines

Most Chef statements are written one per line:

```chef
let first = 10
let second = 20
print first + second
```

A semicolon can also separate statements:

```chef
let first = 10; let second = 20
print first + second
```

For readability, separate lines are recommended.

## 4.2 Comments

Use `#` to write a comment:

```chef
# This is a comment.
let score = 100
```

A comment is ignored by the language parser.

---

# 5. Language fundamentals

## 5.1 Names

Variable and function names must be valid identifiers. Use letters, numbers and underscores, and do not begin a name with a number.

Good names:

```chef
let player_name = "Alex"
let score2 = 50
let total_score = 100
```

Avoid names containing spaces or punctuation.

## 5.2 Indentation

Indent the contents of blocks to make your code readable:

```chef
if score >= 50
    print "Passed"
endif
```

Chef uses explicit block-ending keywords such as `endif`, `endrepeat`, `endwhile` and `endef`. Indentation is for readability; the ending keyword closes the block.

## 5.3 Strings

Strings can use either single or double quotation marks:

```chef
let first = "Hello"
let second = 'World'
```

Common escape sequences include:

| Sequence | Meaning |
|---|---|
| `\n` | New line |
| `\t` | Tab |
| `\r` | Carriage return |
| `\\` | Backslash |
| `\"` | Double quote |
| `\'` | Single quote |
| `\0` | Null character |

Example:

```chef
print "First line\nSecond line"
```

## 5.4 String interpolation

Expressions inside braces in a string are evaluated and inserted into the result:

```chef
let name = "Alex"
let score = 42

print "Player: {name}"
print "Score: {score}"
print "Next score: {score + 1}"
```

Use interpolation when you want to combine text with variable values.

---

# 6. Variables and data types

Chef provides variable declaration and assignment statements.

## 6.1 Declaring a variable with `let`

Use `let` to declare a new variable:

```chef
let username = "Alex"
let score = 100
let is_ready = true
```

A variable cannot be declared twice in the same scope with `let`.

## 6.2 Assigning a value

Use `set` to update an existing variable:

```chef
let score = 10
set score = 20
```

You can also use an assignment statement without `let` to assign a value:

```chef
score = 30
```

Use `set` when you want to make it explicit that the variable must already exist.

## 6.3 Compound assignment

Chef supports these compound assignment operators:

```chef
let score = 10

score += 5
score -= 2
score *= 3
score /= 2
```

These update the existing value using the selected operation.

## 6.4 Data types

| Type | Example | Description |
|---|---|---|
| String | `"Hello"` | Text. |
| Integer | `42` | Whole number. |
| Decimal | `3.14` | Floating-point number. |
| Boolean | `true` / `false` | True or false. |
| Null | `null` | No value. |
| List | `[1, 2, 3]` | Ordered collection. |
| Dictionary | `{"name": "Alex"}` | Key/value collection. |

Example:

```chef
let username = "Alex"
let age = 18
let height = 1.75
let is_member = true
let favourite_colour = null
let scores = [10, 20, 30]
let player = {"name": "Alex", "score": 100}
```

---

# 7. Expressions and operators

Chef evaluates expressions for assignments, conditions, function arguments and other language statements.

## 7.1 Arithmetic operators

| Operator | Meaning | Example |
|---|---|---|
| `+` | Addition | `5 + 2` |
| `-` | Subtraction | `5 - 2` |
| `*` | Multiplication | `5 * 2` |
| `/` | Division | `5 / 2` |
| `//` | Floor division | `5 // 2` |
| `%` | Modulo/remainder | `5 % 2` |
| `**` | Exponentiation | `5 ** 2` |

Example:

```chef
let a = 20
let b = 6

print a + b
print a - b
print a * b
print a / b
print a // b
print a % b
print a ** 2
```

## 7.2 Comparison operators

| Operator | Meaning |
|---|---|
| `==` | Equal to |
| `!=` | Not equal to |
| `<` | Less than |
| `>` | Greater than |
| `<=` | Less than or equal to |
| `>=` | Greater than or equal to |
| `in` | Membership |
| `not in` | Non-membership |
| `is` | Object identity |
| `is not` | Object non-identity |

Examples:

```chef
let age = 20

print age == 20
print age >= 18
print "apple" in ["apple", "banana"]
```

## 7.3 Logical operators

| Operator | Meaning |
|---|---|
| `and` | Both conditions must be true. |
| `or` | At least one condition must be true. |
| `not` | Reverses a truth value. |

Example:

```chef
let age = 20
let verified = true

if age >= 18 and verified
    print "Access granted."
endif
```

## 7.4 Grouping expressions

Use parentheses to make evaluation order clear:

```chef
let result = (5 + 3) * 2
print result
```

---

# 8. Output and input

## 8.1 Printing output

Use `print` to display a value:

```chef
print "Hello"
print 123
print true
```

You can print expressions:

```chef
let price = 10
let quantity = 3

print price * quantity
```

## 8.2 Getting input

Use `input()` to request text from the user:

```chef
let name = input("Enter your name: ")
print "Hello, {name}!"
```

Input is returned as text. Convert or validate it before using it as a number.

Example validation:

```chef
let answer = input("Enter your age: ")

if answer == "18"
    print "You entered 18."
else
    print "You did not enter 18."
endif
```

---

# 9. Conditions

Use `if` to execute code only when a condition is true.

## 9.1 Basic `if`

```chef
let score = 75

if score >= 50
    print "You passed."
endif
```

Every `if` block must end with `endif`.

## 9.2 `else`

Use `else` to provide an alternative:

```chef
let score = 35

if score >= 50
    print "Passed"
else
    print "Failed"
endif
```

## 9.3 Combining conditions

```chef
let age = 20
let has_ticket = true

if age >= 18 and has_ticket
    print "You may enter."
else
    print "You cannot enter."
endif
```

---

# 10. Loops

Loops repeat a block of code.

## 10.1 `repeat`

Use `repeat` when you know how many times a block should run:

```chef
repeat 5
    print "Hello!"
endrepeat
```

The repeat count must be a non-negative integer.

## 10.2 `while`

Use `while` when a block should continue as long as a condition is true:

```chef
let counter = 0

while counter < 5
    print "Counter: {counter}"
    set counter = counter + 1
endwhile
```

Be sure to update variables used in the condition. Otherwise, a loop may never finish.

## 10.3 Loop safety limit

Chef currently limits a loop to 100,000 iterations. This protects against some accidental runaway loops. It is not a substitute for writing a correct stopping condition.

---

# 11. Functions and scope

Functions let you group reusable code.

## 11.1 Defining a function

Use `def` to begin a function and `endef` to close it:

```chef
def greet(name)
    print "Hello, {name}!"
endef
```

## 11.2 Calling a function

Call the function by writing its name and arguments:

```chef
greet("Alex")
```

The runtime also supports command-style calls in appropriate statement contexts:

```chef
greet "Alex"
```

Parentheses are recommended for ordinary function calls because they make arguments explicit.

## 11.3 Parameters

Parameters are names that receive values when a function is called:

```chef
def add(a, b)
    print a + b
endef

add(10, 5)
```

The number of supplied arguments must match the number of parameters.

## 11.4 Returning values

Use `return` to send a value back to the caller:

```chef
def add(a, b)
    return a + b
endef

let total = add(10, 5)
print total
```

A function that reaches its end without returning a value returns `null`.

## 11.5 Local scope

Function parameters and variables declared inside a function belong to that function's local scope.

```chef
let name = "Global"

def example()
    let message = "Local"
    print message
    print name
endef

example()
```

A function can read variables from an enclosing scope. Variables declared inside the function are not automatically added to the outer scope.

## 11.6 Recursion

A function can call itself. This is called recursion.

```chef
def countdown(number)
    if number <= 0
        print "Finished!"
    else
        print number
        countdown(number - 1)
    endif
endef

countdown(5)
```

Chef limits function recursion depth to 100 calls.

---

# 12. Lists, dictionaries and indexing

Chef expressions support Python-style list and dictionary values, indexing and common expression operations.

## 12.1 Lists

A list stores multiple values in order:

```chef
let fruits = ["Apple", "Banana", "Orange"]
```

Access an item by its zero-based index:

```chef
print fruits[0]
print fruits[1]
```

The first item is at index `0`.

## 12.2 Dictionaries

A dictionary stores key/value pairs:

```chef
let player = {
    "name": "Alex",
    "score": 100
}

print player["name"]
print player["score"]
```

Use a key to retrieve its associated value.

## 12.3 Membership

Use `in` to check whether a value appears in a collection:

```chef
let fruits = ["Apple", "Banana"]

if "Apple" in fruits
    print "Apple is in the list."
endif
```

> **Implementation note:** The interpreter evaluates expressions using a restricted set of Python expression operations. This does not mean arbitrary Python statements or Python code can be written directly in a `.chef` file.

---

# 13. Imports and reusable files

Imports let one Chef file use values and functions defined in another.

## 13.1 Importing a file

Suppose your project contains:

```text
MyProject/
    main.chef
    utilities.chef
```

In `utilities.chef`:

```chef
let VERSION = "1.0"

def greet(name)
    print "Hello, {name}!"
endef
```

In `main.chef`:

```chef
import "utilities.chef"

print "Utilities version: {VERSION}"
greet("Alex")
```

Run `main.chef`.

## 13.2 Import paths

Relative import paths are resolved relative to the file doing the import. If the extension is omitted, Chef adds `.chef`.

Both of these are valid:

```chef
import "utilities.chef"
import "utilities"
```

## 13.3 Import caching and circular imports

Imported files are cached during execution. Re-importing a cached file reuses its exported values and functions rather than executing the file again.

Chef detects circular imports and limits import nesting to 50 levels.

---

# 14. Labels, jumps and execution control

Chef supports labels and `go_to` for explicit movement within a script.

## 14.1 Labels

Create a label by writing its name followed by a colon:

```chef
start:
    print "The program started."
```

## 14.2 Jumping to a label

Use `go_to` to jump to a label:

```chef
let counter = 0

start:
print counter

set counter = counter + 1

if counter < 3
    go_to start
endif

print "Finished."
```

Use jumps carefully. A jump that repeatedly returns to the same code without changing its stopping condition can create an endless execution path.

## 14.3 Throwing an error

Use `throw` to stop normal execution and raise a Chef error:

```chef
let score = -1

if score < 0
    throw "Score cannot be negative."
endif
```

## 14.4 Exiting

Use `exit` to stop script execution:

```chef
print "Starting..."
exit

print "This line will not run."
```

`exit` stops the current Chef execution flow.

---

# 15. Commands and command composition

Chef can execute terminal commands from a Chef program. A command statement uses the command name followed by its arguments:

```chef
pwd
ls
```

Arguments are written after the command name:

```chef
mkdir "Example Folder"
```

Commands are handled by Chef Terminal's command manager. Depending on the command, they may be built-in Chef commands, custom `.chef` commands or external programs available to the operating system.

## 15.1 Command arguments

Quote arguments containing spaces:

```chef
cat "notes for today.txt"
```

Command arguments are parsed separately from ordinary function arguments.

## 15.2 Composition with `>>`

The `>>` operator composes statements into a sequence. The composed statements execute in order from left to right.

```chef
echo "First" >> echo "Second"
```

This runs the first command, then the second command.

Composition can also be used with a repeat block written without a body:

```chef
echo "Hello" >> repeat 3
```

This form repeats the composed operation sequence the specified number of times.

## 15.3 Reverse composition with `><`

The `><` operator executes the right-hand statement before the left-hand statement.

```chef
echo "First statement" >< echo "Second statement"
```

The right-hand command runs first, followed by the left-hand command.

These operators are language-level composition operators. They are not interchangeable with the output redirection operator in the next section.

---

# 16. Output redirection

Use `>` to append captured output to a file.

```chef
print "This is saved in a file." > "output.txt"
```

Chef captures output produced by the statement on the left and appends it to the destination file.

## 16.1 Append behaviour

The file is opened in append mode. Existing content is preserved, and new captured output is added at the end.

```chef
print "First entry" > "log.txt"
print "Second entry" > "log.txt"
```

## 16.2 Redirecting a command

Command output can also be redirected:

```chef
ls > "directory.txt"
```

## 16.3 Directories

Chef creates missing parent directories for the destination path when writing redirected output.

## 16.4 Important distinction

| Syntax | Meaning |
|---|---|
| `>>` | Compose statements in execution order. |
| `><` | Execute the right statement before the left statement. |
| `>` | Append captured output to a file. |

---

# 17. Filesystem functions

Chef includes built-in functions for common file operations. These are functions, so call them with parentheses.

Paths are resolved relative to the current script or terminal working directory.

## 17.1 `file_copy(source, destination)`

Copies a file to a destination:

```chef
file_copy("notes.txt", "backup/notes.txt")
```

The destination directory is created if necessary. If the destination is already a directory, the source file is copied into it using the source filename.

## 17.2 `file_move(source, destination)`

Moves a file or directory:

```chef
file_move("old-name.txt", "new-name.txt")
```

## 17.3 `file_find(directory, pattern)`

Searches for files matching a pattern:

```chef
file_find("project", "*.chef")
```

## 17.4 `file_head(filename, amount)`

Displays the first lines of a file. The default amount is 10:

```chef
file_head("notes.txt")
file_head("notes.txt", 5)
```

## 17.5 `file_tail(filename, amount)`

Displays the last lines of a file. The default amount is 10:

```chef
file_tail("notes.txt")
file_tail("notes.txt", 5)
```

## 17.6 `file_count(filename)`

Counts lines, words and characters:

```chef
file_count("notes.txt")
```

The function returns a dictionary containing:

- `lines`
- `words`
- `characters`

Example:

```chef
let result = file_count("notes.txt")
print result["words"]
```

---

# 18. Python plugins

Python plugins let developers extend Chef with Python code.

Plugins are stored in the configured plugin directory, normally:

```text
ChefPlugins/
    example.py
```

## 18.1 Loading a plugin

Use the plugin import form:

```chef
import plugin "example"
```

The plugin name is the Python filename without `.py`.

## 18.2 Plugin requirements

- The plugin must be a `.py` file in the configured plugin directory.
- Its name must be a valid Python identifier.
- The plugin loader checks that the resolved file remains inside the plugin directory.
- Loaded plugins are cached by name unless explicitly reloaded through the plugin manager.

## 18.3 Plugin safety

Python plugins execute Python code with the permissions of the user running Chef. Only load plugins from sources you trust.

The plugin loader is an extension mechanism, not a sandbox for untrusted Python code.

> The precise interface available to a plugin depends on the plugin implementation and the runtime API. Consult the plugin source and project examples before relying on a particular plugin function or registration convention.

---

# 19. Using Chef Terminal

Chef Terminal is the interactive command-line environment for running Chef statements and managing files.

Start it from the project directory:

```powershell
python chef.py
```

You will see a prompt similar to:

```text
Chef [C:\Projects\MyProject] >
```

## 19.1 Entering Chef statements

You can enter language statements directly:

```text
Chef [C:\Projects\MyProject] > print "Hello"
Hello
```

Declare and use variables:

```text
Chef [C:\Projects\MyProject] > let name = "Alex"
Chef [C:\Projects\MyProject] > print name
Alex
```

## 19.2 Entering blocks

When you begin a multi-line block, Chef Terminal switches to a continuation prompt:

```text
Chef [C:\Projects\MyProject] > if true
...     print "Inside the block"
... endif
Inside the block
```

The continuation prompt indicates that Chef is collecting the rest of the block before executing it.

## 19.3 Running a script

You can run a `.chef` file from the terminal:

```text
Chef [C:\Projects\MyProject] > :run hello.chef
```

You can also launch a script through the Python entry point:

```powershell
python chef.py hello.chef
```

## 19.4 Changing directories

Use `cd` to change the current working directory:

```text
Chef [C:\Projects] > cd MyProject
```

Use `pwd` to display the current directory:

```text
Chef [C:\Projects\MyProject] > pwd
```

## 19.5 Persistent history

Chef Terminal stores interactive command history in:

```text
~/.chef_history
```

On Windows, `~` refers to your user home directory.

History can be disabled when launching Chef with `--no-history`.

---

# 20. Built-in terminal commands

Chef Terminal includes built-in commands for navigation, file management and command discovery.

| Command | Purpose | Example |
|---|---|---|
| `pwd` | Print the current working directory. | `pwd` |
| `cd` | Change directory. | `cd Documents` |
| `ls` | List directory contents. | `ls` |
| `dir` | Alias for `ls`. | `dir` |
| `tree` | Display a directory tree. | `tree` |
| `cat` | Display a file's contents. | `cat notes.txt` |
| `mkdir` | Create a directory. | `mkdir projects` |
| `touch` | Create a file. | `touch notes.txt` |
| `rm` | Remove a file or directory. | `rm notes.txt` |
| `echo` | Display text. | `echo "Hello"` |
| `history` | Display command history. | `history` |
| `clear` | Clear the terminal display. | `clear` |
| `help` | Show command help. | `help` |
| `which` | Locate a command. | `which hello` |
| `commands` | List registered Chef commands. | `commands` |
| `plugins` | List available plugins and load status. | `plugins` |
| `exit` | Exit the terminal. | `exit` |

## 20.1 `cd`

```text
cd Documents
```

Return to the previous directory:

```text
cd -
```

Run `cd` without an argument to go to the home directory.

## 20.2 `ls` and `dir`

List the current directory:

```text
ls
```

List a particular directory:

```text
ls Documents
```

## 20.3 `tree`

Show the directory structure:

```text
tree
```

Or specify a directory:

```text
tree Documents
```

The tree display has a maximum traversal depth.

## 20.4 `cat`

Display a file:

```text
cat notes.txt
```

## 20.5 `mkdir`

Create a directory:

```text
mkdir NewFolder
```

## 20.6 `touch`

Create a file:

```text
touch newfile.txt
```

## 20.7 `rm`

Remove a file:

```text
rm oldfile.txt
```

Remove a directory recursively:

```text
rm -r oldfolder
```

Force removal without reporting missing paths:

```text
rm -f oldfile.txt
```

Use destructive commands carefully. Recursive removal can delete the contents of an entire directory tree.

## 20.8 `which`

Find which command will be resolved:

```text
which hello
```

## 20.9 `commands`

List registered Chef commands:

```text
commands
```

## 20.10 `plugins`

Display available plugins and whether they have been loaded:

```text
plugins
```

## 20.11 External programs

If a command is not a registered Chef command or built-in, Chef Terminal attempts to execute it as an external operating-system program.

For example, on Windows:

```text
python --version
```

External programs must be installed and available through the system's executable search path, or be invoked with a valid path.

---

# 21. Creating custom terminal commands

One of Chef's central features is the ability to create terminal commands using ordinary `.chef` files.

## 21.1 Command directories

Chef Terminal loads commands from:

```text
ChefCommands/
    Base/
    Custom/
```

Place your own commands in `Custom/`:

```text
ChefCommands/
    Base/
        ...
    Custom/
        hello.chef
```

The command's name is normally its filename without the `.chef` extension.

For example, `hello.chef` registers the command `hello`.

Files whose names begin with `_` are ignored during command discovery.

## 21.2 Command metadata

Metadata must appear at the beginning of the file as comments. Metadata parsing stops when the first non-comment, non-empty line is encountered.

Supported fields:

| Field | Purpose |
|---|---|
| `Description` | Short explanation of the command. |
| `Author` | Command author. |
| `Version` | Command version. |
| `Usage` | Usage syntax. |
| `Aliases` | Comma-separated alternative names. |

Example:

```chef
# Description: Displays a personalised greeting.
# Author: Your Name
# Version: 1.0
# Usage: hello <name>
# Aliases: hi, greet

def hello(name)
    print "Hello, {name}!"
endef
```

The metadata fields are comments, not Chef statements. Write the `#` at the beginning of each metadata line.

Aliases are separated by commas. Do not use square brackets.

## 21.3 Calling a custom command

After saving the file in `ChefCommands/Custom/`, run:

```text
hello Alex
```

Or use an alias:

```text
hi Alex
```

The command manager passes the parsed arguments to the custom command.

## 21.4 Reloading commands

If Chef Terminal is already open, reload command files with:

```text
:reload
```

This reloads the command registry.

## 21.5 Command help

Show help for a command:

```text
help hello
```

If metadata is present, Chef displays its description, author, version, usage and aliases.

---

# 22. Running scripts and passing arguments

Chef can run a script directly from the command line.

```powershell
python chef.py program.chef
```

Additional positional arguments after the filename are passed to the script.

```powershell
python chef.py greet.chef Alex 42
```

## 22.1 Script arguments

The runtime provides:

| Variable | Meaning |
|---|---|
| `args` | List of arguments passed to the script. |
| `argc` | Number of arguments. |
| `arg0`, `arg1`, ... | Individual arguments by index. |

Example:

```chef
print "Argument count: {argc}"

if argc > 0
    print "First argument: {arg0}"
endif
```

Run:

```powershell
python chef.py greet.chef Alex
```

The script can then access the supplied argument using `arg0`.

Treat command-line arguments as input: validate them before relying on their contents.

## 22.2 Execution context variables

Chef also provides information about the script's execution context:

| Variable | Meaning |
|---|---|
| `opened` | Whether the script was launched in opened-file mode. |
| `script_name` | Script filename without its extension. |
| `script_path` | Full script path. |

Example:

```chef
if opened
    print "Opened directly."
else
    print "Executed from the command line."
endif

print "Script: {script_name}"
print "Path: {script_path}"
```

The `--opened` CLI option can explicitly set opened-file mode.

---

# 23. Command-line options

The `chef.py` entry point supports the following options.

| Option | Purpose |
|---|---|
| `--version` | Display the Chef Terminal version. |
| `--opened` | Set the script's `opened` context variable. |
| `--pause` | Pause after script execution. |
| `--no-history` | Disable persistent command history. |
| `--commands PATH` | Use a custom command directory. |
| `--plugins PATH` | Use a custom Python plugin directory. |
| `--directory PATH` | Set the initial working directory. |

Examples:

Display the version:

```powershell
python chef.py --version
```

Run a script with opened mode:

```powershell
python chef.py --opened program.chef
```

Run without persistent history:

```powershell
python chef.py --no-history
```

Set the initial working directory:

```powershell
python chef.py --directory "C:\Projects"
```

Use custom command and plugin directories:

```powershell
python chef.py --commands "C:\ChefCommands" --plugins "C:\ChefPlugins"
```

Combine options as needed:

```powershell
python chef.py --no-history --directory "C:\Projects" program.chef
```

---

# 24. Errors, limits and troubleshooting

Chef reports errors when it encounters invalid syntax, undefined variables, invalid operations, missing files or runtime failures.

## 24.1 Syntax errors

Example of an incomplete condition:

```chef
if true
    print "Hello"
```

The block needs its closing keyword:

```chef
if true
    print "Hello"
endif
```

## 24.2 Undefined variables

This will fail because `username` has not been declared or assigned:

```chef
print username
```

Declare it first:

```chef
let username = "Alex"
print username
```

## 24.3 Redeclaring variables

Do not declare the same name twice in one scope:

```chef
let score = 10
let score = 20
```

Use assignment to update it:

```chef
let score = 10
set score = 20
```

## 24.4 Missing imports

Check that the imported file exists and that the path is correct:

```chef
import "utilities.chef"
```

Relative imports are based on the importing file's directory.

## 24.5 Infinite or excessive loops

Chef has a maximum of 100,000 iterations per loop. Check that your `while` condition can eventually become false.

## 24.6 Recursion limit

Function recursion is limited to 100 nested calls. Ensure recursive functions have a base case.

## 24.7 Import depth

Import nesting is limited to 50 levels. Circular imports are detected and reported.

## 24.8 Stopping execution

Use `Ctrl+C` to interrupt a running script from the terminal where supported. The interpreter checks for cancellation during loop execution.

Use `exit` when your program needs to stop its own execution normally.

## 24.9 A command is not found

Check the following:

1. Is the `.chef` file inside `ChefCommands/Base/` or `ChefCommands/Custom/`?
2. Does its filename form a valid command name?
3. Is it actually a `.chef` file?
4. If you just added it, did you run `:reload`?
5. Is the command name or alias spelled correctly?

## 24.10 A plugin cannot be loaded

Check that:

- The plugin file is in the configured plugin directory.
- Its filename is a valid identifier.
- The file ends in `.py`.
- The plugin contains valid Python code.
- The plugin is being imported using its filename without `.py`.

---

# 25. Complete example project

This small project demonstrates variables, input, functions, conditions, loops, imports and output redirection.

## 25.1 Project structure

```text
ScoreProject/
    main.chef
    utilities.chef
    output/
```

## 25.2 `utilities.chef`

```chef
def show_title()
    print "======================"
    print "     SCORE TRACKER"
    print "======================"
endef

def get_result(score)
    if score >= 50
        return "Passed"
    else
        return "Failed"
    endif
endef
```

## 25.3 `main.chef`

```chef
import "utilities.chef"

show_title()

let player = input("Player name: ")
let score_text = input("Score (0-100): ")

let score = 0

if score_text == "100"
    set score = 100
else
    if score_text == "50"
        set score = 50
    else
        if score_text == "0"
            set score = 0
        else
            print "This example accepts 0, 50 or 100."
            exit
        endif
    endif
endif

let result = get_result(score)

print "Player: {player}"
print "Score: {score}"
print "Result: {result}"

print "Player: {player}" > "output/results.txt"
print "Score: {score}" > "output/results.txt"
print "Result: {result}" > "output/results.txt"

print "Results saved."
```

Run it from the project directory:

```powershell
python ..\chef\chef.py main.chef
```

The example intentionally uses simple input checks so it can be followed without relying on undocumented conversion functions.

---

# 26. Language quick reference

## 26.1 Keywords

| Keyword | Purpose |
|---|---|
| `let` | Declare a variable. |
| `set` | Update an existing variable. |
| `print` | Output a value. |
| `input` | Read user input. |
| `if` | Start a conditional block. |
| `else` | Alternative conditional branch. |
| `endif` | End a conditional block. |
| `repeat` | Start a counted loop. |
| `endrepeat` | End a counted loop. |
| `while` | Start a conditional loop. |
| `endwhile` | End a conditional loop. |
| `def` | Define a function. |
| `endef` | End a function definition. |
| `return` | Return from a function. |
| `import` | Import a Chef file or plugin. |
| `go_to` | Jump to a label. |
| `throw` | Raise a runtime error. |
| `exit` | Stop script execution. |
| `true` | Boolean true. |
| `false` | Boolean false. |
| `null` | Null value. |
| `and` | Logical AND. |
| `or` | Logical OR. |
| `not` | Logical NOT. |

## 26.2 Operators

| Operator | Purpose |
|---|---|
| `+` | Addition |
| `-` | Subtraction |
| `*` | Multiplication |
| `/` | Division |
| `//` | Floor division |
| `%` | Modulo |
| `**` | Exponentiation |
| `=` | Assignment |
| `+=` | Add and assign |
| `-=` | Subtract and assign |
| `*=` | Multiply and assign |
| `/=` | Divide and assign |
| `==` | Equality |
| `!=` | Inequality |
| `<` | Less than |
| `>` | Greater than, or output redirection in statement syntax |
| `<=` | Less than or equal |
| `>=` | Greater than or equal |
| `>>` | Statement composition |
| `><` | Reverse-order statement composition |

## 26.3 Block endings

| Opening | Closing |
|---|---|
| `if` | `endif` |
| `repeat` | `endrepeat` |
| `while` | `endwhile` |
| `def` | `endef` |

## 26.4 Interactive terminal commands

| Command | Purpose |
|---|---|
| `:help` or `:?` | Show interactive help. |
| `:history` | Show interactive history. |
| `:clear` | Clear the terminal. |
| `:run FILE` | Run a `.chef` file. |
| `:reload` | Reload terminal commands. |
| `:version` | Show the terminal version. |
| `:quit` | Exit the interactive terminal. |
| `:exit` | Exit the interactive terminal. |

The plain commands `quit`, `:quit` and `:exit` also exit the interactive terminal. `clear` clears the display.

---

## Final notes

Chef is actively developed. The implementation in the repository is the source of truth for supported syntax and behaviour. If a feature is changed, update this documentation alongside the code and its tests.

- **Source code:** <https://github.com/JustBoots/chef>
- **Issues and bug reports:** <https://github.com/JustBoots/chef/issues>

When reporting a bug, include the Chef version, the smallest script that reproduces the problem, the command used to run it and the complete error message.
