"""Heating systems: emitters, heating curves, hydronic networks, heat pumps.

Modules
-------
emitters
    Radiators by type and size and underfloor heating (DIN EN 442 characteristic).
system
    Emitters per room, heating circuits and strands of a building, hydraulic
    balancing with valve settings.
placement
    Storey of the heat generator, static pressure and buoyancy, circuits
    balanced for a heat pump.
heating_curve
    Supply temperature over outside temperature.
hydraulics
    Pipes, valves, pumps and their control modes, mixing valves, hydraulic
    separator; Newton solution of flows and temperatures.
pump_control
    Control mode and head of the pumps, part load and electricity, spread and
    hydraulic separator seen from the boiler and the heat pump.
heat_pump
    COP model, capacity, bivalence, seasonal performance factor.
performance_map
    What a heat pump can do over source and supply temperature: Carnot
    fraction or datasheet table.
devices
    Heat pumps from YAML files, shipped with the package or your own.
boiler
    Condensing gas boiler: efficiency over the return temperature.
schematic
    Hydraulic schematics: symbols for boiler, pump, valve, radiator,
    underfloor heating, mixing valve and separator, pipes coloured by
    temperature.
examples
    Example systems, among them a storey-wise system with a hydraulic
    separator and a one-pipe bypass.
"""

from .emitters import Emitter, log_mean_excess
from .heating_curve import HeatingCurve
from .hydraulics import HydraulicNetwork, Pipe, Pump, Source, Valve
from .system import HeatingCircuit, HeatingSystem, Strand, Tap, balance
from .placement import fill_pressure, heat_pump_balance, move_generator
from .heat_pump import HeatPump, distance_for_level, seasonal_performance, sound_pressure_level
from .devices import example_heat_pump, heat_pump_names, load_heat_pump

__all__ = ["Emitter", "log_mean_excess", "HeatingCurve", "HydraulicNetwork", "Pipe", "Pump", "Source",
           "Valve", "HeatingCircuit", "HeatingSystem", "Strand", "Tap", "balance", "HeatPump",
           "example_heat_pump", "heat_pump_names", "load_heat_pump",
           "fill_pressure", "heat_pump_balance", "move_generator", "distance_for_level", "seasonal_performance", "sound_pressure_level"]
