# Plugs

Plugs give phases access to devices and services. This example defines a {class}`~openhtf.core.base_plugs.BasePlug` subclass and uses it in a phase with {func}`~openhtf.plugs.plug`.

It also shows `with_plugs()`, which creates several phases from one phase function by substituting subclasses of the same plug. Use it when the same test runs on several interfaces, such as the four ports of a quad-NIC board.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/with_plugs.py).

```{literalinclude} ../../examples/with_plugs.py
:caption: examples/with_plugs.py
:language: python
:lines: 14-
```

The example uses these plugs:

```{literalinclude} ../../examples/example_plugs.py
:caption: examples/example_plugs.py
:language: python
:lines: 14-
```
