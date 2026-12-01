set(utils_gui_globjects_STAT_SRCS
   GLIncludes.h
   GUICursorDialog.h
   GUICursorDialog.cpp
   GUIGLObjectPopupMenu.cpp
   GUIGLObjectPopupMenu.h
   GUIGlObject.cpp
   GUIGlObject.h
   GUIGlObjectStorage.cpp
   GUIGlObjectStorage.h
   GUIGlObjectTypes.h
   GUIGlObject_AbstractAdd.cpp
   GUIGlObject_AbstractAdd.h
   GUIShapeContainer.cpp
   GUIShapeContainer.h
   GUIPointOfInterest.cpp
   GUIPointOfInterest.h
   GUIPolygon.cpp
   GUIPolygon.h
)

add_library(utils_gui_globjects STATIC ${utils_gui_globjects_STAT_SRCS})
set_property(TARGET utils_gui_globjects PROPERTY PROJECT_LABEL "z_utils_gui_globjects")
target_link_libraries(utils_gui_globjects PUBLIC utils_common utils_foxtools utils_geom utils_gui_div utils_gui_images
                      utils_gui_settings utils_gui_windows utils_options utils_shapes utils_sysframe utils_xml
                      ${OPENSCENEGRAPH_LIBRARIES})
