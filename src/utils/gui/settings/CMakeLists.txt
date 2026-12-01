set(utils_gui_settings_STAT_SRCS
   GUICompleteSchemeStorage.cpp
   GUICompleteSchemeStorage.h
   GUIPropertyScheme.h
   GUIPropertySchemeStorage.h
   GUISettingsHandler.cpp
   GUISettingsHandler.h
   GUIVisualizationSettings.cpp
   GUIVisualizationSettings.h
)

add_library(utils_gui_settings STATIC ${utils_gui_settings_STAT_SRCS})
set_property(TARGET utils_gui_settings PROPERTY PROJECT_LABEL "z_utils_gui_settings")
target_link_libraries(utils_gui_settings PUBLIC utils_common utils_distribution utils_foxtools utils_gui_div utils_gui_images
                      utils_gui_windows utils_iodevices utils_sysframe utils_xml)
