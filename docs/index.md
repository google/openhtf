# OpenHTF

OpenHTF is a Python library for writing hardware tests. It handles test setup, execution, teardown and result recording, so you can focus on test logic. It works on the lab bench and on the manufacturing floor.

```python
import openhtf as htf


@htf.measures(htf.Measurement("voltage").in_range(3.2, 3.4))
def check_voltage(test):
    test.measurements.voltage = 3.3


htf.Test(check_voltage).execute(test_start=lambda: "DUT-001")
```

Install it with `pip install openhtf`. See {doc}`installation` for details.

```{toctree}
:maxdepth: 2

installation
getting_started
tutorial
examples/index
event_sequence
api/index
contributing
```
