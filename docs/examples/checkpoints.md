# Checkpoints

A {func}`~openhtf.util.checkpoints.checkpoint` stops the test if any earlier phase had a failed measurement. Without a checkpoint, failed measurements don't stop the test. The example reuses the phases from the [measurements example](measurements.md).

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/checkpoints.py).

```{literalinclude} ../../examples/checkpoints.py
:caption: examples/checkpoints.py
:language: python
:lines: 14-
```
