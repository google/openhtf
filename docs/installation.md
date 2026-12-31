# Installation

OpenHTF requires Python 3.11 or later. Install the latest release with pip:

```shell
pip install openhtf
```

To install from source, clone the [repository](https://github.com/google/openhtf) and install it from the clone:

```shell
pip install .
```

Some examples need protocol buffer code, which the build generates. This requires the protocol buffer compiler. See [Contributing](contributing.md) for how to set up a development environment.

## Optional dependencies

Install an extra with `pip install "openhtf[<extra>]"`.

| Extra | Adds |
| --- | --- |
| `usb_plugs` | USB, ADB and fastboot plugs |
| `serial_collection_plug` | Serial collection plug |
| `update_units` | Unit table updates |
| `examples` | Packages the examples use |
