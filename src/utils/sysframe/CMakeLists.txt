set(utils_sysframe_STAT_SRCS
   GeoConvHelper.cpp
   GeoConvHelper.h
   SystemFrame.cpp
   SystemFrame.h
   XMLHelpers.cpp
   XMLHelpers.h
)

add_library(utils_sysframe STATIC ${utils_sysframe_STAT_SRCS})
set_property(TARGET utils_sysframe PROPERTY PROJECT_LABEL "z_utils_sysframe")
target_link_libraries(utils_sysframe PUBLIC utils_common utils_geom utils_options utils_xml utils_iodevices ${PROJ_LIBRARY})
