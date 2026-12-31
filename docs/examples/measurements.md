# Measurements

Declare measurements on a phase and set them through `test.measurements`. The example covers validators from {mod}`openhtf.util.validators`, units, and dimensions ({class}`~openhtf.core.measurements.Dimension`).

Measurement names must be valid Python variable names. You can't declare the same measurement name twice on one phase.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/measurements.py).

```{literalinclude} ../../examples/measurements.py
:caption: examples/measurements.py
:language: python
:lines: 14-
```
