# Everything together

One test that combines plugs, measurements, attachments, and {class}`~openhtf.core.phase_descriptor.PhaseOptions`, plus a monitor ({func}`~openhtf.core.monitors.monitors`). Several phases run in sequence through a {class}`~openhtf.core.test_descriptor.Test`. Output callbacks write a JSON file, a pickle file, and a console summary.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/all_the_things.py).

```{literalinclude} ../../examples/all_the_things.py
:caption: examples/all_the_things.py
:language: python
:lines: 14-
```
