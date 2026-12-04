add_subdirectory(dialogs)

set(gui_STAT_SRCS
   GUIApplicationWindow.cpp
   GUIApplicationWindow.h
   GUIEvent_SimulationEnded.h
   GUIEvent_SimulationLoaded.h
   GUIGlobals.cpp
   GUIGlobals.h
   GUIManipulator.h
   GUIManipulator.cpp
   GUILoadThread.cpp
   GUILoadThread.h
   GUIRunThread.cpp
   GUIRunThread.h
   GUISUMOViewParent.cpp
   GUISUMOViewParent.h
   GUITLLogicPhasesTrackerWindow.cpp
   GUITLLogicPhasesTrackerWindow.h
   GUIViewTraffic.cpp
   GUIViewTraffic.h
   TraCIServerAPI_GUI.cpp
   TraCIServerAPI_GUI.h
)

add_library(gui STATIC ${gui_STAT_SRCS})
add_dependencies(gui generate-version-h)
set_property(TARGET gui PROPERTY PROJECT_LABEL "z_gui")
target_link_libraries(gui PUBLIC foreign_tcpip gui_dialogs mesosim microsim microsim_devices microsim_lcmodels microsim_output
                      microsim_traffic_lights microsim_transportables microsim_trigger netload traciserver
                      utils_common utils_distribution utils_emissions utils_foxtools utils_geom utils_gui_cursors
                      utils_gui_div utils_gui_globjects utils_gui_images utils_gui_settings utils_gui_shortcuts
                      utils_gui_windows utils_options utils_shapes utils_sysframe utils_traction_wire utils_vehicle utils_xml
                      ${FFMPEG_LIBRARIES} ${OPENSCENEGRAPH_LIBRARIES})
if (OPENSCENEGRAPH_FOUND)
    target_link_libraries(gui PUBLIC osgview)
endif ()
