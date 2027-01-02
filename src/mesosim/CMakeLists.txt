
########### next target ###############

SET(mesosim_STAT_SRCS
   MEInductLoop.cpp
   MEInductLoop.h
   MELoop.cpp
   MELoop.h
   MEPartition.cpp
   MEPartition.h
   MESegment.cpp
   MESegment.h
   MELSegment.cpp
   MELSegment.h
   METriggeredCalibrator.cpp
   METriggeredCalibrator.h
   MEVehicle.cpp
   MEVehicle.h
   MEVehicleControl.cpp
   MEVehicleControl.h
   METypeHandler.cpp
   METypeHandler.h
)

add_library(mesosim STATIC ${mesosim_STAT_SRCS})
set_property(TARGET mesosim PROPERTY PROJECT_LABEL "z_mesosim")
target_link_libraries(mesosim PUBLIC microsim microsim_devices microsim_output microsim_traffic_lights microsim_transportables
                      microsim_trigger utils_common utils_distribution utils_geom utils_options utils_sysframe
                      utils_vehicle utils_xml)


########### install files ###############




#original Makefile.am contents follow:

#noinst_LIBRARIES = libmesosim.a
#
#libmesosim_a_SOURCES = MEInductLoop.cpp MEInductLoop.h \
#MELoop.cpp MELoop.h \
#MESegment.cpp MESegment.h \
#METriggeredCalibrator.cpp METriggeredCalibrator.h \
#MEVehicle.cpp MEVehicle.h \
#MEVehicleControl.cpp MEVehicleControl.h
