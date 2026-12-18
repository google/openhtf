# Stop on first failure

Stop the test at the first failed phase. Set `stop_on_first_failure` in one of two ways: call {meth}`Test.configure() <openhtf.core.test_descriptor.Test.configure>`, or load it into the configuration with {meth}`CONF.load() <openhtf.util.configuration.Configuration.load>`. The configuration option lets you toggle the behavior dynamically. It is useful when you expect the test to fail anyway, and during debugging.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/stop_on_first_failure.py).

```{literalinclude} ../../examples/stop_on_first_failure.py
:caption: examples/stop_on_first_failure.py
:language: python
:lines: 14-
```
