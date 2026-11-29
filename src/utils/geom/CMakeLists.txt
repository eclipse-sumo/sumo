set(utils_geom_STAT_SRCS
   AbstractPoly.h
   Boundary.cpp
   Boundary.h
   Bresenham.cpp
   Bresenham.h
   GeomConvHelper.cpp
   GeomConvHelper.h
   GeoConvHelper.cpp
   GeoConvHelper.h
   GeomHelper.cpp
   GeomHelper.h
   Position.cpp
   Position.h
   PositionVector.cpp
   PositionVector.h
   Triangle.cpp
   Triangle.h
)

add_library(utils_geom STATIC ${utils_geom_STAT_SRCS})
set_property(TARGET utils_geom PROPERTY PROJECT_LABEL "z_utils_geom")
target_link_libraries(utils_geom PUBLIC utils_common utils_options utils_iodevices utils_xml ${PROJ_LIBRARY})
