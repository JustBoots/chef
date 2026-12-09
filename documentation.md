# Chef Language
## Official Language & Command Development Documentation

**Documentation version:** 1.0  
**Language:** Chef  
**File extension:** `.chef`  
**Runtime:** Chef Terminal  
**Plugin language:** Python (`.py`)

---

# 1. Introduction

Chef is a lightweight scripting language designed to work alongside Chef Terminal.

It allows users to:
- Write and execute scripts.
- Create reusable terminal commands.
- Define variables and functions.
- Perform mathematical calculations.
- Use conditional statements and loops.
- Import other Chef scripts.
- Extend functionality through Python plugins.
- Interact with the Windows filesystem and external programs.

Chef uses the `.chef` file extension.

A single `.chef` file can function as both an executable script and a reusable terminal command.

## 1.1 Basic example

```chef
print "Hello, world!"
```

Save this as `hello.chef` and execute it through Chef Terminal.

---

# 2. Running Chef Files

Chef files can be executed in several ways.

## 2.1 Double-clicking a file

Once Chef Terminal has been installed and `.chef` file association has been configured, users can double-click any `.chef` file in Windows Explorer.

Chef Terminal will launch and execute the selected file.

Files launched this way have the built-in variable `opened` set to `true`.

## 2.2 Running through Chef Terminal

Open Chef Terminal and execute:

```text
hello.chef
```

Alternatively:

```text
python chef.py hello.chef
```

When a file is executed this way, `opened` is set to `false`.

## 2.3 Execution context

Chef provides built-in variables that describe how a script was launched.

| Variable | Description |
|---|---|
| `opened` | Whether the file was opened directly. |
| `script_name` | Name of the executing file. |
| `script_path` | Full path to the executing file. |

Example:

```chef
if opened
    print "This file was opened directly."
else
    print "This file was executed through Chef Terminal."
endif
```

These variables are provided automatically by the runtime.

---

# 3. File Structure and Metadata

Chef files support metadata at the beginning of the file.

Metadata describes the file and helps Chef Terminal register and display custom commands.

## 3.1 Metadata fields

| Field | Description |
|---|---|
| `Description` | Explains what the file or command does. |
| `Author` | Identifies its creator. |
| `Version` | Specifies its version. |
| `Usage` | Shows how to use the command. |
| `Aliases` | Defines alternative command names. |

Example:

```chef
Description: Displays a personalised greeting
Author: Elliot
Version: 1.0
Usage: hello <name>
Aliases: [hi, greet]
```

Metadata is optional for ordinary scripts.

## 3.2 Comments

Comments begin with `#`.

```chef
# This is a comment.

print "Hello!"
```

Comments are ignored during execution.

---

# 4. Variables

Variables store information that can be reused throughout a script.

## 4.1 Creating variables

Use `let` to declare a variable.

```chef
let username = "Elliot"
let age = 20
let score = 100
let active = true
```

## 4.2 Changing variables

Use `set` to change an existing variable.

```chef
let score = 100

set score = 150
```

`let` creates a variable, while `set` modifies an existing one.

## 4.3 Displaying variables

Use curly braces to insert variables into text.

```chef
let username = "Elliot"

print "Welcome, {username}!"
```

Output:

```text
Welcome, Elliot!
```

---

# 5. Data Types

Chef supports the following basic data types.

| Type | Example |
|---|---|
| String | `"Hello"` |
| Integer | `100` |
| Decimal | `10.5` |
| Boolean | `true` / `false` |
| Null | `null` |
| List | `[1, 2, 3]` |

Example:

```chef
let username = "Chef"
let version = 1.0
let enabled = true
let items = ["Apple", "Banana", "Orange"]
```

---

# 6. Mathematical Operations

Chef supports standard mathematical operators.

| Operator | Operation |
|---|---|
| `+` | Addition |
| `-` | Subtraction |
| `*` | Multiplication |
| `/` | Division |
| `//` | Floor division |
| `%` | Modulo |
| `**` | Exponentiation |

Example:

```chef
let first = 20
let second = 10

let addition = first + second
let subtraction = first - second
let multiplication = first * second
let division = first / second

print "Addition: {addition}"
print "Subtraction: {subtraction}"
print "Multiplication: {multiplication}"
print "Division: {division}"
```

---

# 7. Input and Output

## 7.1 Printing information

Use `print` to display text or an expression.

```chef
print "Hello, world!"
print 100
```

## 7.2 Receiving input

Use `input` to request information from the user.

```chef
print "What is your name?"

input username

print "Hello, {username}!"
```

The entered value is stored as a string.

---

# 8. Conditional Statements

Conditional statements allow scripts to make decisions.

## 8.1 If statements

```chef
let age = 20

if age >= 18
    print "You are an adult."
endif
```

## 8.2 If and else

```chef
let score = 45

if score >= 50
    print "You passed!"
else
    print "You failed."
endif
```

## 8.3 Comparison operators

| Operator | Meaning |
|---|---|
| `==` | Equal to |
| `!=` | Not equal to |
| `>` | Greater than |
| `<` | Less than |
| `>=` | Greater than or equal to |
| `<=` | Less than or equal to |

## 8.4 Logical operators

| Operator | Meaning |
|---|---|
| `and` | Both conditions must be true. |
| `or` | At least one condition must be true. |
| `not` | Reverses a condition. |

Example:

```chef
let age = 20
let verified = true

if age >= 18 and verified == true
    print "Access granted."
else
    print "Access denied."
endif
```

---

# 9. Loops

Loops repeat sections of code.

## 9.1 Repeat

Use `repeat` to execute a block a specified number of times.

```chef
repeat 5
    print "Hello!"
endrepeat
```

## 9.2 While

Use `while` to repeat a block while a condition remains true.

```chef
let counter = 0

while counter < 5
    print "Counter: {counter}"
    set counter = counter + 1
endwhile
```

## 9.3 Loop limits

Chef has a maximum loop iteration limit to prevent accidental infinite execution.

The default runtime limit is 100,000 iterations.

---

# 10. Functions

Functions allow users to create reusable sections of code.

## 10.1 Defining functions

Use `def` and `endef`.

```chef
def greeting()
    print "Hello!"
endef
```

## 10.2 Calling functions

```chef
greeting()
```

## 10.3 Function parameters

Functions can receive arguments.

```chef
def greeting(name)
    print "Hello, {name}!"
endef

greeting("Elliot")
```

## 10.4 Multiple parameters

```chef
def introduce(name, age)
    print "My name is {name}."
    print "I am {age} years old."
endef

introduce("Elliot", 20)
```

## 10.5 Returning values

Functions can return values using `return`.

```chef
def add(first, second)
    return first + second
endef

let result = add(10, 20)

print "Result: {result}"
```

---

# 11. Navigation and Script Control

## 11.1 go_to

`go_to` moves execution to a specified line number.

```chef
print "Starting..."

go_to 6

print "This line will be skipped."

print "Finished!"
```

Line numbers start at 1 and refer to physical lines in the source file, including blank lines and comments.

Use this feature carefully. Uncontrolled jumps can create infinite loops.

## 11.2 Stopping scripts

Users can interrupt a running script using:

- `Ctrl+C`
- `Escape`

The interpreter should check for cancellation during loops and after execution jumps.

## 11.3 Exit

Use `exit` to stop script execution.

```chef
print "Starting..."

exit

print "This will never execute."
```

---

# 12. Importing Chef Scripts

Chef scripts can import other `.chef` files.

```chef
import "utilities.chef"
```

Imported files can provide reusable functions and variables.

Example `utilities.chef`:

```chef
def greet(name)
    print "Hello, {name}!"
endef

let VERSION = "1.0"
```

Main script:

```chef
import "utilities.chef"

greet("Elliot")

print "Utilities version: {VERSION}"
```

Imports should be resolved relative to the importing script, with safeguards against circular imports.

---

# 13. Python Plugins

Chef supports extending its functionality through Python plugins.

Plugins are stored in:

```text
ChefPlugins/
```

For example:

```text
ChefTerminal/
├── chef.py
├── ChefPlugins/
│   ├── calculator.py
│   └── file_tools.py
└── examples/
    └── example.chef
```

## 13.1 Importing a plugin

Use the standard import syntax:

```chef
import calculator
```

## 13.2 Using plugin functions

Example `calculator.py`:

```python
VERSION = "1.0"

def add(first, second):
    return first + second

def subtract(first, second):
    return first - second
```

Chef script:

```chef
import calculator

let result = calculator.add(10, 20)

print "Result: {result}"
print "Plugin version: {calculator.VERSION}"
```

## 13.3 Creating your own plugin

1. Create a Python file inside `ChefPlugins`.
2. Define functions and variables.
3. Import the plugin in a `.chef` script.
4. Call its functions using `plugin_name.function_name()`.

Plugins should be treated as trusted code because Python plugins can execute normal Python operations with the permissions of the running user.

---

# 14. Custom Commands

Chef files can also be registered as terminal commands.

Place custom command files inside:

```text
ChefCommands/Custom/
```

Built-in commands belong inside:

```text
ChefCommands/Base/
```

## 14.1 Creating a command

Example `hello.chef`:

```chef
Description: Displays a personalised greeting
Author: Your Name
Version: 1.0
Usage: hello <name>
Aliases: [hi, greet]

def hello(name)
    print "Hello, {name}!"
    print "Welcome to Chef Terminal."
endef
```

## 14.2 Using a command

After Chef Terminal loads the command, users can execute:

```text
hello Elliot
```

Or use an alias:

```text
hi Elliot
```

## 14.3 Command help

Users can inspect command information with:

```text
help hello
```

The terminal should display the command's description, author, version, usage and aliases.

## 14.4 Command development guidelines

When creating custom commands:

- Give commands descriptive names.
- Include useful metadata.
- Provide a clear usage description.
- Validate user arguments.
- Display helpful error messages.
- Avoid overwriting existing built-in commands.
- Document any external dependencies.

---

# 15. Built-in Terminal Commands

Chef Terminal provides a collection of built-in commands.

| Command | Description |
|---|---|
| `help` | Displays available commands. |
| `help <command>` | Displays information about a command. |
| `cd` | Changes the working directory. |
| `pwd` | Displays the current directory. |
| `ls` | Lists directory contents. |
| `dir` | Lists directory contents. |
| `tree` | Displays a directory tree. |
| `cat` | Displays file contents. |
| `mkdir` | Creates directories. |
| `touch` | Creates files. |
| `rm` | Removes files. |
| `rm -r` | Removes directories recursively. |
| `echo` | Displays text. |
| `history` | Displays command history. |
| `clear` | Clears the terminal. |
| `exit` | Closes Chef Terminal. |

External commands may also be executed when available on the system PATH.

---

# 16. Error Handling

Chef should report errors with the filename and line number whenever possible.

Example:

```text
[CHEF ERROR]
hello.chef:12: Undefined variable: username
```

Common errors include:

| Error | Meaning |
|---|---|
| Undefined variable | A variable was used before being declared. |
| Invalid expression | An expression could not be evaluated. |
| Missing block terminator | A block is missing its closing statement. |
| Unknown command | The requested command does not exist. |
| Import not found | An imported file could not be located. |
| Loop iteration limit exceeded | A loop exceeded its allowed iterations. |
| Maximum execution depth exceeded | Too many nested calls or blocks were executed. |

---

# 17. Complete Example

The following example demonstrates several Chef language features together.

Save as `showcase.chef`.

```chef
Description: Chef language demonstration
Author: Chef Documentation
Version: 1.0
Usage: showcase

print "================================"
print "       CHEF SHOWCASE"
print "================================"

if opened
    print "Execution mode: Opened"
else
    print "Execution mode: Terminal"
endif

let username = "Chef"
let score = 100

print "Welcome, {username}!"

input name

print "Hello, {name}!"

if score >= 50
    print "You passed!"
else
    print "You failed!"
endif

repeat 3
    print "Chef is running!"
endrepeat

def calculate(first, second)
    return first + second
endef

let result = calculate(10, 20)

print "Calculation result: {result}"

print "================================"
print "       SHOWCASE COMPLETE"
print "================================"
```

---

# 18. Language Reference

| Keyword | Purpose |
|---|---|
| `let` | Declare a variable. |
| `set` | Modify a variable. |
| `print` | Display information. |
| `input` | Receive user input. |
| `if` | Begin a conditional. |
| `else` | Define an alternative conditional branch. |
| `endif` | End a conditional. |
| `repeat` | Begin a counted loop. |
| `endrepeat` | End a counted loop. |
| `while` | Begin a conditional loop. |
| `endwhile` | End a conditional loop. |
| `def` | Define a function. |
| `endef` | End a function. |
| `return` | Return a value from a function. |
| `import` | Import another Chef file or Python plugin. |
| `go_to` | Jump to a source line. |
| `throw` | Raise an error. |
| `exit` | Stop execution. |

---

# 19. Compatibility and Implementation Status

This document defines the intended Chef language specification. It is not a guarantee that every feature is already available in the current Chef Terminal 3.0.0 interpreter.

The following features need to be implemented and tested before this document can be considered a fully supported language reference:

- Unified parsing of metadata, scripts and command definitions.
- Automatic `.chef` file association and opened-mode detection.
- Read-only execution metadata variables.
- Python plugin loading and function/value access.
- Function return values inside expressions.
- `go_to` execution and line tracking.
- Escape-key cancellation alongside Ctrl+C.
- Import caching and circular-import protection.
- Reliable nested block parsing.
- Consistent error reporting.

**The goal is for every `.chef` file to follow one language specification, regardless of whether it is double-clicked, executed from Chef Terminal, imported by another script or registered as a reusable command.**