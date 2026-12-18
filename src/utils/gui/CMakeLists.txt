set(utils_gui_STAT_SRCS
   div/GLHelper.cpp
   div/GLHelper.h
   div/GLObjectValuePassConnector.h
   div/GUIBasePersonHelper.cpp
   div/GUIBasePersonHelper.h
   div/GUIBaseVehicleHelper.cpp
   div/GUIBaseVehicleHelper.h
   div/GUIDesigns.cpp
   div/GUIDesigns.h
   div/GUIDialog_GLChosenEditor.cpp
   div/GUIDialog_GLChosenEditor.h
   div/GUIDottedGeometry.cpp
   div/GUIDottedGeometry.h
   div/GUIGeometry.cpp
   div/GUIGeometry.h
   div/GUIGlobalSelection.cpp
   div/GUIGlobalSelection.h
   div/GUIGlobalViewObjectsHandler.cpp
   div/GUIGlobalViewObjectsHandler.h
   div/GUIGlobalViewUpdater.cpp
   div/GUIGlobalViewUpdater.cpp
   div/GUIIOGlobals.cpp
   div/GUIIOGlobals.h
   div/GUIMessageWindow.cpp
   div/GUIMessageWindow.h
   div/GUIParam_PopupMenu.cpp
   div/GUIParam_PopupMenu.h
   div/GUIParameterTableItem.h
   div/GUIParameterTableWindow.cpp
   div/GUIParameterTableWindow.h
   div/GUIPersistentWindowPos.cpp
   div/GUIPersistentWindowPos.h
   div/GUISelectedStorage.cpp
   div/GUISelectedStorage.h
   div/GUIUserIO.cpp
   div/GUIUserIO.h
   div/GUIVideoEncoder.h
   div/GUIViewObjectsHandler.cpp
   div/GUIViewObjectsHandler.h
   div/GUIViewUpdater.cpp
   div/GUIViewUpdater.h
   globjects/GLIncludes.h
   globjects/GUICursorDialog.h
   globjects/GUICursorDialog.cpp
   globjects/GUIGLObjectPopupMenu.cpp
   globjects/GUIGLObjectPopupMenu.h
   globjects/GUIGlObject.cpp
   globjects/GUIGlObject.h
   globjects/GUIGlObjectStorage.cpp
   globjects/GUIGlObjectStorage.h
   globjects/GUIGlObjectTypes.h
   globjects/GUIGlObject_AbstractAdd.cpp
   globjects/GUIGlObject_AbstractAdd.h
   globjects/GUIShapeContainer.cpp
   globjects/GUIShapeContainer.h
   globjects/GUIPointOfInterest.cpp
   globjects/GUIPointOfInterest.h
   globjects/GUIPolygon.cpp
   globjects/GUIPolygon.h
   images/GUIIconSubSys.cpp
   images/GUIIconSubSys.h
   images/GUITextureSubSys.cpp
   images/GUITextureSubSys.h
   images/GUIIcons.h
   images/GUITexturesHelper.cpp
   images/GUITexturesHelper.h
   images/GUITextures.h
   images/POIIcons.cpp
   images/POIIcons.h
   images/VClassIcons.cpp
   images/VClassIcons.h
   settings/GUICompleteSchemeStorage.cpp
   settings/GUICompleteSchemeStorage.h
   settings/GUIPropertyScheme.h
   settings/GUIPropertySchemeStorage.h
   settings/GUISettingsHandler.cpp
   settings/GUISettingsHandler.h
   settings/GUIVisualizationSettings.cpp
   settings/GUIVisualizationSettings.h
   tracker/GUIParameterTracker.cpp
   tracker/GUIParameterTracker.h
   tracker/TrackerValueDesc.cpp
   tracker/TrackerValueDesc.h
   windows/GUIAppEnum.h
   windows/GUIDanielPerspectiveChanger.cpp
   windows/GUIDanielPerspectiveChanger.h
   windows/GUIDialog_EditViewport.cpp
   windows/GUIDialog_EditViewport.h
   windows/GUIDialog_ViewSettings.cpp
   windows/GUIDialog_ViewSettings.h
   windows/GUIGlChildWindow.cpp
   windows/GUIGlChildWindow.h
   windows/GUIMainWindow.cpp
   windows/GUIMainWindow.h
   windows/GUINewsFeed.cpp
   windows/GUINewsFeed.h
   windows/GUIPerspectiveChanger.cpp
   windows/GUIPerspectiveChanger.h
   windows/GUISUMOAbstractView.cpp
   windows/GUISUMOAbstractView.h
   windows/GUIDialog_ChooserAbstract.cpp
   windows/GUIDialog_ChooserAbstract.h
   foxwidgets/MFXButtonTooltip.cpp
   foxwidgets/MFXButtonTooltip.h
   foxwidgets/MFXCheckButtonTooltip.cpp
   foxwidgets/MFXCheckButtonTooltip.h
   foxwidgets/MFXCheckableButton.cpp
   foxwidgets/MFXCheckableButton.h
   foxwidgets/MFXComboBoxIcon.cpp
   foxwidgets/MFXComboBoxIcon.h
   foxwidgets/MFXDecalsTable.cpp
   foxwidgets/MFXDecalsTable.h
   foxwidgets/MFXLCDLabel.cpp
   foxwidgets/MFXLCDLabel.h
   foxwidgets/MFXLabelTooltip.cpp
   foxwidgets/MFXLabelTooltip.h
   foxwidgets/MFXLinkLabel.cpp
   foxwidgets/MFXLinkLabel.h
   foxwidgets/MFXMenuButtonTooltip.cpp
   foxwidgets/MFXMenuButtonTooltip.h
   foxwidgets/MFXSevenSegment.cpp
   foxwidgets/MFXSevenSegment.h
   foxwidgets/MFXStaticToolTip.cpp
   foxwidgets/MFXStaticToolTip.h
   foxwidgets/MFXTextFieldIcon.cpp
   foxwidgets/MFXTextFieldIcon.h
   foxwidgets/MFXTextFieldSearch.cpp
   foxwidgets/MFXTextFieldSearch.h
   foxwidgets/MFXToggleButtonTooltip.cpp
   foxwidgets/MFXToggleButtonTooltip.h
   foxwidgets/MFXTreeListDynamic.cpp
   foxwidgets/MFXTreeListDynamic.h
)

add_library(utils_gui STATIC ${utils_gui_STAT_SRCS})
set_property(TARGET utils_gui PROPERTY PROJECT_LABEL "z_utils_gui")
if (MSVC)
    target_link_libraries(utils_gui PUBLIC opengl32 glu32)
endif ()
target_link_libraries(utils_gui PUBLIC utils_common utils_distribution utils_foxtools utils_geom utils_gui_cursors
                      utils_importio utils_options utils_shapes utils_sysframe utils_xml
                      ${FFMPEG_LIBRARIES} ${GL2PS_LIBRARIES} ${GDAL_LIBRARY} ${OPENSCENEGRAPH_LIBRARIES})
if (HAVE_CURL)
    target_link_libraries(utils_gui PUBLIC CURL::libcurl)
endif ()
if (FREETYPE_FOUND)
    set_property(SOURCE div/GLHelper.cpp APPEND PROPERTY COMPILE_DEFINITIONS FONS_USE_FREETYPE_FALLBACK)
    target_link_libraries(utils_gui PUBLIC Freetype::Freetype)
endif ()

add_subdirectory(events)
add_subdirectory(cursors)
add_subdirectory(shortcuts)
