set(microsim_trigger_STAT_SRCS
   MSCalibrator.cpp
   MSCalibrator.h
   MSLaneParameterTrigger.cpp
   MSLaneParameterTrigger.h
   MSLaneSpeedTrigger.cpp
   MSLaneSpeedTrigger.h
   MSChargingStation.h
   MSChargingStation.cpp
   MSTriggeredRerouter.cpp
   MSTriggeredRerouter.h
   MSOverheadWire.cpp
   MSOverheadWire.h
   MSStoppingPlaceRerouter.h
   MSStoppingPlaceRerouter.cpp
)

add_library(microsim_trigger STATIC ${microsim_trigger_STAT_SRCS})
set_property(TARGET microsim_trigger PROPERTY PROJECT_LABEL "z_microsim_trigger")
target_link_libraries(microsim_trigger PUBLIC mesosim microsim microsim_devices microsim_output microsim_traffic_lights
                      microsim_transportables utils_common utils_distribution utils_options utils_traction_wire
                      utils_vehicle utils_xml)
