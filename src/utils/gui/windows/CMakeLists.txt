set(utils_gui_windows_STAT_SRCS
   GUIAppEnum.h
   GUIDanielPerspectiveChanger.cpp
   GUIDanielPerspectiveChanger.h
   GUIDialog_EditViewport.cpp
   GUIDialog_EditViewport.h
   GUIDialog_ViewSettings.cpp
   GUIDialog_ViewSettings.h
   GUIGlChildWindow.cpp
   GUIGlChildWindow.h
   GUIMainWindow.cpp
   GUIMainWindow.h
   GUINewsFeed.cpp
   GUINewsFeed.h
   GUIPerspectiveChanger.cpp
   GUIPerspectiveChanger.h
   GUISUMOAbstractView.cpp
   GUISUMOAbstractView.h
   GUIDialog_ChooserAbstract.cpp
   GUIDialog_ChooserAbstract.h
)

add_library(utils_gui_windows STATIC ${utils_gui_windows_STAT_SRCS})
set_property(TARGET utils_gui_windows PROPERTY PROJECT_LABEL "z_utils_gui_windows")
if (MSVC)
    target_link_libraries(utils_gui_windows PUBLIC opengl32 glu32)
endif ()
target_link_libraries(utils_gui_windows PUBLIC utils_common utils_foxtools utils_geom utils_gui_cursors utils_gui_div
                      utils_gui_globjects utils_gui_images utils_gui_settings utils_importio utils_options
                      utils_shapes utils_sysframe ${FFMPEG_LIBRARIES} ${GL2PS_LIBRARIES} ${GDAL_LIBRARY}
                      ${OPENSCENEGRAPH_LIBRARIES})
if (HAVE_CURL)
    target_link_libraries(utils_gui_windows PUBLIC CURL::libcurl)
endif ()
