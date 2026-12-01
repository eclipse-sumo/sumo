
########### next target ###############

SET(mesogui_STAT_SRCS
   GUIMEInductLoop.cpp
   GUIMEInductLoop.h
   GUIMEVehicle.cpp
   GUIMEVehicle.h
   GUIMEVehicleControl.cpp
   GUIMEVehicleControl.h
)

foreach(source IN LISTS mesogui_STAT_SRCS)
    target_sources(gui PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/${source}")
endforeach()
