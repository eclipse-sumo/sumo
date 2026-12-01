
########### next target ###############

SET(guinetload_STAT_SRCS
   GUIDetectorBuilder.cpp
   GUIDetectorBuilder.h
   GUIEdgeControlBuilder.cpp
   GUIEdgeControlBuilder.h
   GUITriggerBuilder.cpp
   GUITriggerBuilder.h
)

foreach(source IN LISTS guinetload_STAT_SRCS)
    target_sources(gui PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/${source}")
endforeach()
