set(utils_gui_images_STAT_SRCS
   GUIIconSubSys.cpp
   GUIIconSubSys.h
   GUITextureSubSys.cpp
   GUITextureSubSys.h
   GUIIcons.h
   GUITexturesHelper.cpp
   GUITexturesHelper.h
   GUITextures.h
   POIIcons.cpp
   POIIcons.h
   VClassIcons.cpp
   VClassIcons.h
)

add_library(utils_gui_images STATIC ${utils_gui_images_STAT_SRCS})
set_property(TARGET utils_gui_images PROPERTY PROJECT_LABEL "z_utils_gui_images")
target_link_libraries(utils_gui_images PUBLIC utils_common utils_foxtools utils_gui_div utils_gui_globjects
                      utils_gui_windows utils_options utils_xml)
