set(utils_gui_tracker_STAT_SRCS
   GUIParameterTracker.cpp
   GUIParameterTracker.h
   TrackerValueDesc.cpp
   TrackerValueDesc.h
)

add_library(utils_gui_tracker STATIC ${utils_gui_tracker_STAT_SRCS})
set_property(TARGET utils_gui_tracker PROPERTY PROJECT_LABEL "z_utils_gui_tracker")
target_link_libraries(utils_gui_tracker PUBLIC utils_common utils_foxtools utils_gui_div utils_gui_globjects utils_gui_images
                      utils_gui_windows utils_iodevices)
