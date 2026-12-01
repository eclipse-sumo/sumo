
########### next target ###############

SET(netload_STAT_SRCS
   NLDetectorBuilder.h
   NLDetectorBuilder.cpp
   NLDiscreteEventBuilder.h
   NLDiscreteEventBuilder.cpp
   NLEdgeControlBuilder.h
   NLEdgeControlBuilder.cpp
   NLJunctionControlBuilder.h
   NLJunctionControlBuilder.cpp
   NLBuilder.h
   NLBuilder.cpp
   NLHandler.h
   NLHandler.cpp
   NLNetShapeHandler.h
   NLNetShapeHandler.cpp
   NLTriggerBuilder.h
   NLTriggerBuilder.cpp
)

add_library(netload STATIC ${netload_STAT_SRCS})
set_property(TARGET netload PROPERTY PROJECT_LABEL "z_netload")
target_link_libraries(netload PUBLIC mesosim microsim microsim_actions microsim_devices microsim_output microsim_traffic_lights
                      microsim_trigger traciserver utils_common utils_geom utils_iodevices utils_options utils_shapes
                      utils_sysframe utils_vehicle utils_xml)


########### install files ###############




#original Makefile.am contents follow:

#noinst_LIBRARIES = libnetload.a
#
#libnetload_a_SOURCES = NLDetectorBuilder.h NLDetectorBuilder.cpp \
#NLDiscreteEventBuilder.h NLDiscreteEventBuilder.cpp \
#NLEdgeControlBuilder.h NLEdgeControlBuilder.cpp \
#NLJunctionControlBuilder.h NLJunctionControlBuilder.cpp \
#NLBuilder.h NLBuilder.cpp \
#NLHandler.h NLHandler.cpp \
#NLTriggerBuilder.h NLTriggerBuilder.cpp
