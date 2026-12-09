# Hello world

A test with one phase. The phase logs a message through `test.logger` and sets one measurement, declared with {func}`~openhtf.core.phase_descriptor.measures` and {class}`~openhtf.core.measurements.Measurement`. The test writes its record to a JSON file with {class}`~openhtf.output.callbacks.json_factory.OutputToJSON` and asks the operator for a DUT ID with {func}`~openhtf.plugs.user_input.prompt_for_test_start`.

Phases receive a {class}`~openhtf.core.test_descriptor.TestApi` object as their first argument. Use it to set measurements and to log.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/hello_world.py).

```{literalinclude} ../../examples/hello_world.py
:caption: examples/hello_world.py
:language: python
:lines: 14-
```
