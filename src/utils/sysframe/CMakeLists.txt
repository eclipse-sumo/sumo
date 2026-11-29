set(utils_sysframe_STAT_SRCS
   SystemFrame.cpp
   SystemFrame.h
)

add_library(utils_sysframe STATIC ${utils_sysframe_STAT_SRCS})
set_property(TARGET utils_sysframe PROPERTY PROJECT_LABEL "z_utils_sysframe")
target_link_libraries(utils_sysframe PUBLIC utils_common utils_options utils_xml utils_iodevices)
