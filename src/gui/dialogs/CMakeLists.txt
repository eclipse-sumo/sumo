set(gui_dialogs_STAT_SRCS
   GUIDialog_AboutSUMO.cpp
   GUIDialog_AboutSUMO.h
   GUIDialog_Feedback.cpp
   GUIDialog_Feedback.h
   GUIDialog_AppSettings.cpp
   GUIDialog_AppSettings.h
   GUIDialog_Breakpoints.cpp
   GUIDialog_Breakpoints.h
   GUIDialog_HallOfFame.cpp
   GUIDialog_HallOfFame.h
   GUIDialog_GLObjChooser.cpp
   GUIDialog_GLObjChooser.h
   GUIDialog_SimulationInputs.cpp
   GUIDialog_SimulationInputs.h
   GUIDialog_VehicleStops.cpp
   GUIDialog_VehicleStops.h
)

add_library(gui_dialogs STATIC ${gui_dialogs_STAT_SRCS})
set_property(TARGET gui_dialogs PROPERTY PROJECT_LABEL "z_gui_dialogs")
target_link_libraries(gui_dialogs PUBLIC gui utils_common utils_foxtools utils_gui utils_options)
add_dependencies(gui_dialogs generate-version-h)
