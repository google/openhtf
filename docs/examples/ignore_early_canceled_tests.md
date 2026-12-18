# Skipping canceled test records

Exclude test records from the output callbacks when the test was aborted before a DUT ID was set. Such records are unlikely to hold useful data. Here, "aborted" means a `KeyboardInterrupt`. Records from other errors before the DUT ID is set are kept, since they can help with debugging.

This fits tests that wait for an operator to enter the DUT ID at the start, as with {func}`~openhtf.plugs.user_input.prompt_for_test_start`.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/ignore_early_canceled_tests.py).

```{literalinclude} ../../examples/ignore_early_canceled_tests.py
:caption: examples/ignore_early_canceled_tests.py
:language: python
:lines: 14-
```
