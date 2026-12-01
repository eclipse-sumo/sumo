SET(guisim_STAT_SRCS
   Command_Hotkey_InductionLoop.cpp
   Command_Hotkey_InductionLoop.h
   Command_Hotkey_TrafficLight.cpp
   Command_Hotkey_TrafficLight.h
   GUIBusStop.cpp
   GUIBusStop.h
   GUIContainer.cpp
   GUIContainer.h
   GUIParkingArea.cpp
   GUIParkingArea.h
   GUIDetectorWrapper.cpp
   GUIDetectorWrapper.h
   GUIE2Collector.cpp
   GUIE2Collector.h
   GUIE3Collector.cpp
   GUIE3Collector.h
   GUIEdge.cpp
   GUIEdge.h
   GUIEventControl.cpp
   GUIEventControl.h
   GUIInductLoop.cpp
   GUIInductLoop.h
   GUIInstantInductLoop.cpp
   GUIInstantInductLoop.h
   GUIJunctionWrapper.cpp
   GUIJunctionWrapper.h
   GUILane.cpp
   GUILane.h
   GUILaneSpeedTrigger.cpp
   GUILaneSpeedTrigger.h
   GUIPerson.cpp
   GUIPerson.h
   GUINet.cpp
   GUINet.h
   GUITrafficLightLogicWrapper.cpp
   GUITrafficLightLogicWrapper.h
   GUITriggeredRerouter.cpp
   GUITriggeredRerouter.h
   GUIOverheadWire.cpp
   GUIOverheadWire.h
   GUICalibrator.cpp
   GUICalibrator.h
   GUIChargingStation.cpp
   GUIChargingStation.h
   GUIBaseVehicle.cpp
   GUIBaseVehicle.h
   GUIVehicle.cpp
   GUIVehicle.h
   GUIVehicleControl.cpp
   GUIVehicleControl.h
   GUITransportableControl.cpp
   GUITransportableControl.h
)

add_library(guisim STATIC ${guisim_STAT_SRCS})
set_property(TARGET guisim PROPERTY PROJECT_LABEL "z_guisim")
target_link_libraries(guisim PUBLIC gui mesogui mesosim microsim microsim_devices microsim_lcmodels microsim_output
                      microsim_traffic_lights microsim_transportables microsim_trigger utils_common utils_emissions
                      utils_foxtools utils_geom utils_gui_div utils_gui_globjects utils_gui_images utils_gui_settings
                      utils_gui_windows utils_iodevices utils_options utils_shapes utils_traction_wire utils_vehicle utils_xml
                      ${OPENSCENEGRAPH_LIBRARIES})
