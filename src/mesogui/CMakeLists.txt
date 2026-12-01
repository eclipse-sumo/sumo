
########### next target ###############

SET(mesogui_STAT_SRCS
   GUIMEInductLoop.cpp
   GUIMEInductLoop.h
   GUIMEVehicle.cpp
   GUIMEVehicle.h
   GUIMEVehicleControl.cpp
   GUIMEVehicleControl.h
)

add_library(mesogui STATIC ${mesogui_STAT_SRCS})
set_property(TARGET mesogui PROPERTY PROJECT_LABEL "z_mesogui")
target_link_libraries(mesogui PUBLIC gui guisim mesosim microsim microsim_devices microsim_traffic_lights utils_emissions
                      utils_foxtools utils_geom utils_gui_div utils_gui_globjects utils_gui_settings utils_vehicle)


########### install files ###############




#original Makefile.am contents follow:

#noinst_LIBRARIES = libmesogui.a
#
#libmesogui_a_SOURCES = GUIMEInductLoop.cpp GUIMEInductLoop.h \
#GUIMEVehicle.cpp GUIMEVehicle.h \
#GUIMEVehicleControl.cpp GUIMEVehicleControl.h
