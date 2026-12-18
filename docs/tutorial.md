# Tutorial: test a resistor

This tutorial builds an OpenHTF test that measures a resistor and fails it when the value is out of tolerance. You apply a voltage with a power supply, read the current with a multimeter, and calculate the resistance with Ohm's law, $R = V / I$. Along the way you use measurements, validators, plugs and the configuration system.

You can run the test with the instruments or in simulation mode. Simulation needs no hardware, but the values are random, so the test fails.

The finished files are in [`examples/resistor_tutorial/`](https://github.com/google/openhtf/tree/master/examples/resistor_tutorial).

## Set up

Create a virtual environment, install OpenHTF, and create a folder for the tutorial files.

```shell
python -m venv .venv-htf
source .venv-htf/bin/activate
pip install openhtf
```

The plugs you add later talk to the instruments with [PyVISA](https://pyvisa.readthedocs.io). The plug module imports it even in simulation mode, so install it now:

```shell
pip install pyvisa pyvisa-py pyusb
```

## Write the first test

A test is a Python program that creates a {class}`~openhtf.core.test_descriptor.Test` from one or more phases and calls {meth}`~openhtf.core.test_descriptor.Test.execute`. A phase is a function that takes the test object as its first argument. Create `main_test.py` with an empty phase:

```python
# main_test.py
import openhtf as htf


def resistor_test(test):
    """A placeholder phase that we fill in later."""


def main():
    test = htf.Test(resistor_test)
    test.execute()


if __name__ == "__main__":
    main()
```

Run it. A phase that does nothing passes:

```shell
$ python main_test.py

======================= test: openhtf_test  outcome: PASS ======================
```

## Add a measurement

A measurement is a named value that a phase records. Declare it with the {func}`~openhtf.core.phase_descriptor.measures` decorator and a {class}`~openhtf.core.measurements.Measurement`. The phase result depends on the measurement.

```python
@htf.measures(
    htf.Measurement("resistor_val").doc("Computed resistor value")
)
def resistor_test(test):
    """A placeholder phase that we fill in later."""
```

The phase declares `resistor_val` but never sets it, so the test fails:

```shell
$ python main_test.py

======================= test: openhtf_test  outcome: FAIL ======================
```

The output doesn't say why. Add a {class}`~openhtf.output.callbacks.console_summary.ConsoleSummary` output callback to see the reason. OpenHTF calls output callbacks when the test finishes.

```python
from openhtf.output.callbacks import console_summary


def main():
    test = htf.Test(resistor_test)
    test.add_output_callbacks(console_summary.ConsoleSummary())
    test.execute()
```

```shell
$ python main_test.py
:FAIL
failed phase: resistor_test [ran for 0.00 sec]
  failed_item: resistor_val (Outcome.UNSET)
    measured_value: UNSET
    validators:


======================= test: openhtf_test  outcome: FAIL ======================
```

The measurement is `UNSET`. Set it through `test.measurements`. For now, use a placeholder value:

```python
@htf.measures(
    htf.Measurement("resistor_val").doc("Computed resistor value")
)
def resistor_test(test):
    test.measurements["resistor_val"] = 10
```

## Talk to the instruments with plugs

The phase needs a multimeter and a power supply. In OpenHTF, a plug is a class that wraps a device or service. A plug subclasses {class}`~openhtf.core.base_plugs.BasePlug`, and OpenHTF creates it before the phases run and calls its `tearDown()` method afterward. Phases get plugs through the {func}`~openhtf.plugs.plug` decorator and never construct them.

This tutorial doesn't cover how to write plugs. Use the ones in [`resistor_plugs.py`](https://github.com/google/openhtf/blob/master/examples/resistor_tutorial/resistor_plugs.py). They drive a Rigol DM858 multimeter and a Rigol DP932E power supply, and each has a `simulate` argument that bypasses the hardware. Copy the file next to `main_test.py`.

Declare each plug on the phase with a keyword. OpenHTF passes the plug instance to the phase argument of the same name:

```python
import resistor_plugs


@htf.measures(
    htf.Measurement("resistor_val").doc("Computed resistor value")
)
@htf.plug(dmm=resistor_plugs.MultimeterPlug)
@htf.plug(supply=resistor_plugs.PowerSupplyPlug)
def resistor_test(
    test,
    dmm: resistor_plugs.MultimeterPlug,
    supply: resistor_plugs.PowerSupplyPlug,
) -> None:
    test.measurements["resistor_val"] = 10
```

## Measure the resistance

Now replace the placeholder. Connect to both instruments, apply a voltage, read the current, and calculate the resistance. Add `units.OHM` from {mod}`openhtf.util.units` so the record states the unit.

```python
import time

from openhtf.util import units


@htf.measures(
    htf.Measurement("resistor_val")
    .doc("Computed resistor value")
    .with_units(units.OHM)
)
@htf.plug(dmm=resistor_plugs.MultimeterPlug)
@htf.plug(supply=resistor_plugs.PowerSupplyPlug)
def resistor_test(
    test,
    dmm: resistor_plugs.MultimeterPlug,
    supply: resistor_plugs.PowerSupplyPlug,
) -> None:
    supply.connect()
    dmm.connect()

    input_voltage = 4  # volts
    supply.set_voltage(input_voltage)
    time.sleep(3)  # let the voltage and current settle

    # read_current() returns (timestamp, reading)
    current = float(dmm.read_current()[1])
    test.measurements["resistor_val"] = round(input_voltage / current, 3)
```

To run against hardware, wire the power supply, the resistor, and the multimeter's ammeter in series, then run `python main_test.py`. To run without hardware, skip to [Simulate the instruments](#simulate-the-instruments).

## Fail bad resistors

The test currently passes whatever it measures. A validator turns a measurement into a pass/fail check. For a 5.6 kΩ resistor with a ±5 % tolerance, the passing range is 5320 Ω to 5880 Ω. Add it to the measurement with `in_range`, which applies the {class}`~openhtf.util.validators.InRange` validator:

```python
@htf.measures(
    htf.Measurement("resistor_val")
    .doc("Computed resistor value")
    .in_range(5320, 5880)
    .with_units(units.OHM)
)
@htf.plug(dmm=resistor_plugs.MultimeterPlug)
@htf.plug(supply=resistor_plugs.PowerSupplyPlug)
def resistor_test(test, dmm, supply) -> None:
    ...  # the body is unchanged
```

A resistor outside the range now fails the test, and the console summary shows the validator that failed. `InRange` is one of the built-in validators in {mod}`openhtf.util.validators`. You can also write your own.

## Simulate the instruments

The plugs take a `simulate` argument, but `@htf.plug(dmm=resistor_plugs.MultimeterPlug)` constructs them with no arguments. To pass `simulate`, use the configuration system in {mod}`openhtf.util.configuration`. Declare a configuration value, load it, and bind it to the plug constructors with {func}`~openhtf.util.configuration.bind_init_args`:

```python
from openhtf.util import configuration

CONF = configuration.CONF
SIMULATE_MODE = CONF.declare(
    "simulate", default_value=False, description="Set simulation mode"
)
CONF.load(simulate=True)  # set to False to use the instruments

MultimeterPlug = configuration.bind_init_args(
    resistor_plugs.MultimeterPlug, SIMULATE_MODE
)
PowerSupplyPlug = configuration.bind_init_args(
    resistor_plugs.PowerSupplyPlug, SIMULATE_MODE
)
```

Then use the bound classes in the phase decorators:

```python
@htf.plug(dmm=MultimeterPlug)
@htf.plug(supply=PowerSupplyPlug)
def resistor_test(test, dmm, supply) -> None:
    ...  # the body is unchanged
```

In simulation mode, the multimeter plug returns a random current between 1 A and 10 A. At 4 V, that is a resistance between 0.4 Ω and 4 Ω, outside the validator's range, so the simulated test fails. It still exercises the whole test sequence.

You can also load configuration values from a YAML file with {meth}`~openhtf.util.configuration.Configuration.load_from_file` or from a dictionary with {meth}`~openhtf.util.configuration.Configuration.load_from_dict`.

## The finished test

```{literalinclude} ../examples/resistor_tutorial/main_test.py
:language: python
:caption: examples/resistor_tutorial/main_test.py
```

## Next steps

- {doc}`examples/index` has runnable scripts for more features, such as phase groups, branches and checkpoints.
- {doc}`event_sequence` describes what OpenHTF does, in order, during a test.
