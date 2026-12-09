import time
VERSION = "1.0"
AUTHOR = "Chef Plugin Example"

def wait(seconds):
    time.sleep(seconds)

def greet(name):
    return f"Hello, {name}!"


def add(first, second):
    return first + second


def multiply(first, second):
    return first * second
