---
title: GenericParameters
---

# Introduction

Generic parameters allow an arbitrary mapping of string keys to string
values. They can be used for user-defined data storage but some
key/value pairs also affect the simulation.

The following objects support the definition of custom parameters in
their XML definitions:

- Edge
- Lane
- Person
- Vehicle
- Stop
- VehicleType
- PoI
- Polygon
- Route
- TrafficLight
- ChargingStation
- ParkingArea
- Calibrator
- Rerouter
- VariableSpeedSign

Parameters support the following functionality

- editing in [netedit](../Netedit/editModesCommon.md#generic_parameters)
- Supplying additional information to the user (via
  [sumo-gui](../sumo-gui.md) [dialogs](../sumo-gui.md#plotting_object_properties), [text annotations](../sumo-gui.md#textual_annotations) or when inspecting XML files)
- reading and writing [via TraCI](../TraCI/GenericParameters.md).
- retaining custom information when [saving and loading simulation state](SaveAndLoad.md)

# XML Parameter Definition

Parameters are always defined as child elements of the respective
object:

```xml
<vType id="t0" maxSpeed="12.3">
  <param key="last paint job" value="1959"/>
</vType>
```

```xml
<vehicle id="v0" route="route0" depart="0">
  <param key="answer to everything" value="42"/>
</vehicle>
```

# Changing Lane Parameters at Given Times

A `variableParameter` element in an {{AdditionalFile}} sets a parameter of one or more lanes at given simulation times.

```xml
<additional>
    <variableParameter id="vp0" lanes="middle_0 middle_1" key="myKey">
        <step time="0" value="2.8"/>
        <step time="100" value="47.22"/>
    </variableParameter>
</additional>
```

| Attribute Name | Value Type        | Description                                     |
| -------------- | ----------------- | ----------------------------------------------- |
| **id**         | id (string)       | The id of the element                           |
| **lanes**      | ids (string list) | The ids of the lanes that shall be affected     |
| **key**        | string            | The key of the lane parameter that shall be set |

Each `step` element has the following attributes:

| Attribute Name | Value Type | Description                               |
| -------------- | ---------- | ----------------------------------------- |
| **time**       | time       | Time at which the value shall be set      |
| **value**      | string     | The new value of the parameter            |

The steps must be sorted by time. Before the time of the first step the lanes keep the parameter value which they had before. Steps before the begin of the simulation are applied during loading. When a [state is loaded](SaveAndLoad.md) with `traci.simulation.loadState`, the steps are applied anew for the time of the state. A parameter of a lane should be set by one `variableParameter` element only, because the steps before the begin or before the time of the state are applied element by element.

The element sets the parameter only. It can be read with [TraCI](../TraCI/GenericParameters.md) and does not change lane attributes such as the speed limit or the friction coefficient. These can be changed with a [variable speed sign](Variable_Speed_Signs.md). netedit does not support the element.

# Special parameters that affect behavior

Some parameters are *special* and affect (or reflect) simulation behavior in the following ways:

- [setting up devices on a per-vehicle basis](../Definition_of_Vehicles,_Vehicle_Types,_and_Routes.md#devices)
- customizing the functionality of [actuated traffic lights](../Simulation/Traffic_Lights.md#parameters)
- configuring vehicle types for use with the [electric vehicle model](../Models/Electric.md)
- tracking the [public transport 'tripId' that may change at stops](../Definition_of_Vehicles,_Vehicle_Types,_and_Routes.md#stops_and_waypoints).
- setting [transient junction model parameters](../Definition_of_Vehicles,_Vehicle_Types,_and_Routes.md#transient_parameters)
- customizing [parking search traffic (cruising for parking)](Rerouter.md#rerouting_to_an_alternative_parking_area) and [charging station search](Stationfinder.md#charging_station_target_function)
- customizing the algorithm [for optimizing routes with scheduled stops under network disruptions](Rerouter.md#skipping_stops_and_optimizing_reached_stops)
- customizing [automated train overtaking](Rerouter.md#rerouting_to_a_railroad_siding_to_be_overtaken_by_a_faster_train)
- customizing emission model [PHEMlight5 parameters](../Models/Emissions/PHEMlight5.md#dynamic_modification_of_parameters)
- customizing emission behavior with respect to [engine-shutoff](../Models/Emissions.md#standing_vehicles)
- configuring [parameters of carFollowModel and laneChangeModel  via TraCI](../TraCI/Change_Vehicle_State.md#supported_lanechangemodel_parameters)
- retrieving [parameters of carFollowModel and laneChangeModel via TraCI](../TraCI/Vehicle_Value_Retrieval.md#supported_lanechangemodel_parameters)
- configuring [device parameters via TraCI](../TraCI/Change_Vehicle_State.md#supported_device_parameters)
- retrieving [device parameters via TraCI](../TraCI/Vehicle_Value_Retrieval.md#supported_device_parameters) (some devices have read-only parameters)
- modeling dynamic mass,length,shape and vClass when [attaching trailers or railcars during simulation](../Specification/Logistics.md#trailers_and_rail_cars)

# Special parameters that affect visualization

Some parameters are *special* and affect how vehicles and other objects are drawn in sumo-gui:

- configuring the [visualization](Railways.md#trains) of trains
- defining [public transport stops that are sometimes invisible](Public_Transport.md#virtual_stops)
- configuring the [visualization](Public_Transport.md#bus_stops) of persons waiting at a busStop
- configuring [seats, doors and optical scaling](../Definition_of_Vehicles%2C_Vehicle_Types%2C_and_Routes.md#carriages_custom_visualization)

