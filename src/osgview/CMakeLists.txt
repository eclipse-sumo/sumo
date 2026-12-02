SET(osgview_STAT_SRCS
   GUIOSGHeader.h
   GUIOSGBuilder.cpp
   GUIOSGBuilder.h
   GUIOSGView.cpp
   GUIOSGView.h
   GUIOSGPerspectiveChanger.h
   GUIOSGPerspectiveChanger.cpp
   GUIOSGManipulator.h
   GUIOSGManipulator.cpp
)

add_library(osgview STATIC ${osgview_STAT_SRCS})
set_property(TARGET osgview PROPERTY PROJECT_LABEL "z_osgview")
target_link_libraries(osgview PUBLIC gui guisim microsim microsim_traffic_lights microsim_transportables utils_common
                      utils_foxtools utils_geom utils_gui_div utils_gui_globjects utils_gui_images utils_gui_settings
                      utils_gui_windows utils_shapes utils_sysframe ${OPENSCENEGRAPH_LIBRARIES})
