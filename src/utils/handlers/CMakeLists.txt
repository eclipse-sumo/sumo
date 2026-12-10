set(utils_handlers_STAT_SRCS
   AdditionalHandler.h
   AdditionalHandler.cpp
   CommonHandler.h
   CommonHandler.cpp
   CommonXMLStructure.h
   CommonXMLStructure.cpp
   DataHandler.h
   DataHandler.cpp
   GeneralHandler.h
   GeneralHandler.cpp
   RouteHandler.h
   RouteHandler.cpp
   MeanDataHandler.h
   MeanDataHandler.cpp
   TemplateHandler.h
   TemplateHandler.cpp
)

add_library(utils_handlers STATIC ${utils_handlers_STAT_SRCS})
set_property(TARGET utils_handlers PROPERTY PROJECT_LABEL "z_utils_handlers")
target_link_libraries(utils_handlers PUBLIC utils_common utils_options utils_xml utils_geom
                      utils_shapes utils_vehicle utils_distribution ${XercesC_LIBRARIES})
