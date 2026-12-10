import unittest

from interpreter import ChefError, ChefInterpreter


class InterfaceReflectionTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.interpreter = ChefInterpreter(output=self.output.append)

    def run_chef(self, source):
        return self.interpreter.execute_source(source)

    def test_interface_contract_and_runtime_checks(self):
        self.run_chef('''interface Drawable
 def draw(self)
 endef
endinterface
class Sprite : Drawable
 def draw(self)
  return "drawn"
 endef
endclass
sprite = Sprite()
print sprite.draw()
print isinstance(sprite, Drawable)
print issubclass(Sprite, Drawable)
print implements(sprite, Drawable)
''')
        self.assertEqual(self.output, ["drawn", "true", "true", "true"])

    def test_missing_interface_method_is_rejected(self):
        with self.assertRaisesRegex(ChefError, "does not implement interface method 'draw'"):
            self.run_chef('''interface Drawable
 def draw(self)
 endef
endinterface
class Sprite : Drawable
endclass
''')

    def test_interface_method_arity_is_checked(self):
        with self.assertRaisesRegex(ChefError, "must accept 1 argument"):
            self.run_chef('''interface Resizable
 def resize(self, width)
 endef
endinterface
class Sprite : Resizable
 def resize(self)
  return null
 endef
endclass
''')

    def test_interface_inheritance(self):
        self.run_chef('''interface Drawable
 def draw(self)
 endef
endinterface
interface Animated : Drawable
 def animate(self)
 endef
endinterface
class Sprite : Animated
 def draw(self)
  return "draw"
 endef
 def animate(self)
  return "animate"
 endef
endclass
sprite = Sprite()
print isinstance(sprite, Drawable)
print isinstance(sprite, Animated)
print is_type(sprite, "Drawable")
''')
        self.assertEqual(self.output, ["true", "true", "true"])

    def test_inherited_class_keeps_interface_implementation(self):
        self.run_chef('''interface Named
 def name(self)
 endef
endinterface
class Base : Named
 def name(self)
  return "base"
 endef
endclass
class Child(Base)
endclass
child = Child()
print isinstance(child, Named)
''')
        self.assertEqual(self.output, ["true"])

    def test_subclass_override_must_preserve_inherited_interface_arity(self):
        with self.assertRaisesRegex(ChefError, "must accept 1 argument"):
            self.run_chef('''interface Resizable
 def resize(self, width)
 endef
endinterface
class Base : Resizable
 def resize(self, width)
  return null
 endef
endclass
class Child(Base)
 def resize(self)
  return null
 endef
endclass
''')

    def test_reflection_lists_methods_properties_and_members(self):
        self.run_chef('''class Item
 def init(self)
  self.value = 3
 endef
 def get(self)
  return self.value
 endef
 @property
 def label(self)
  return "item"
 endef
endclass
item = Item()
print members_of(item)
print methods_of(item)
print properties_of(item)
print "get" in dir(item)
print hasattr(item, "value")
print getattr(item, "value")
setattr(item, "value", 8)
print item.value
''')
        self.assertEqual(self.output, ["[get, init, label, value]", "[get, init]", "[label]", "true", "true", "3", "8"])

    def test_reflection_lists_declared_interfaces(self):
        self.run_chef('''interface Named
 def name(self)
 endef
endinterface
class Person : Named
 def name(self)
  return "Ada"
 endef
endclass
print interfaces_of(Person())
''')
        self.assertEqual(self.output, ["[<interface 'Named'>]"])

    def test_multiple_interfaces_and_reflection_helpers(self):
        self.run_chef('''interface A
 def first(self)
 endef
endinterface
interface B
 def second(self)
 endef
endinterface
interface C : A, B
 def third(self)
 endef
endinterface
class Value : C
 def first(self)
  return 1
 endef
 def second(self)
  return 2
 endef
 def third(self)
  return 3
 endef
endclass
value = Value()
print is_interface(C)
print interface_methods(C)
print len(mro_of(value))
print len(interfaces_of(value))
print is_type(value, "B")
''')
        self.assertEqual(self.output, ["true", "[first, second, third]", "1", "3", "true"])

    def test_non_interface_cannot_be_implemented(self):
        with self.assertRaisesRegex(ChefError, "Every base must be a Chef class or interface"):
            self.run_chef('''class Child : 42
endclass
''')


if __name__ == "__main__":
    unittest.main()
