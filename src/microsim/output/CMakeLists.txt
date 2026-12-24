set(microsim_output_STAT_SRCS
   MSCrossSection.h
   MSDetectorControl.cpp
   MSDetectorControl.h
   MSDetectorFileOutput.h
   MSDetectorFileOutput.cpp
   MSE2Collector.cpp
   MSE2Collector.h
   MSE3Collector.cpp
   MSE3Collector.h
   MSInductLoop.cpp
   MSInductLoop.h
   MSInstantInductLoop.cpp
   MSInstantInductLoop.h
   MSMeanData.cpp
   MSMeanData.h
   MSMeanData_Emissions.cpp
   MSMeanData_Emissions.h
   MSMeanData_Harmonoise.cpp
   MSMeanData_Harmonoise.h
   MSMeanData_Net.cpp
   MSMeanData_Net.h
   MSMeanData_Amitran.cpp
   MSMeanData_Amitran.h
   MSRouteProbe.cpp
   MSRouteProbe.h
   MSVTypeProbe.cpp
   MSVTypeProbe.h
   MSXMLRawOut.cpp
   MSXMLRawOut.h
   MSFCDExport.cpp
   MSFCDExport.h
   MSAmitranTrajectories.cpp
   MSAmitranTrajectories.h
   MSBatteryExport.cpp
   MSBatteryExport.h
   MSChargingStationExport.cpp
   MSChargingStationExport.h
   MSStopOut.cpp
   MSStopOut.h
   MSWaitingOut.cpp
   MSWaitingOut.h
   MSEmissionExport.cpp
   MSEmissionExport.h
   MSVTKExport.cpp
   MSVTKExport.h
   MSFullExport.cpp
   MSFullExport.h
   MSQueueExport.cpp
   MSQueueExport.h
   MSElecHybridExport.cpp
   MSElecHybridExport.h
)

add_library(microsim_output STATIC ${microsim_output_STAT_SRCS})
set_property(TARGET microsim_output PROPERTY PROJECT_LABEL "z_microsim_output")
target_link_libraries(microsim_output PUBLIC mesosim microsim microsim_cfmodels microsim_devices microsim_lcmodels
                      microsim_traffic_lights microsim_transportables microsim_trigger utils_common utils_distribution
                      utils_emissions utils_geom utils_options utils_shapes utils_sysframe utils_vehicle utils_xml)
