set(utils_iodevices_STAT_SRCS
   CSVFormatter.cpp
   CSVFormatter.h
   OutputDevice.cpp
   OutputDevice.h
   OutputDevice_CERR.cpp
   OutputDevice_CERR.h
   OutputDevice_COUT.cpp
   OutputDevice_COUT.h
   OutputDevice_File.cpp
   OutputDevice_File.h
   OutputDevice_Network.cpp
   OutputDevice_Network.h
   OutputDevice_String.cpp
   OutputDevice_String.h
   OutputFormatter.h
   PlainXMLFormatter.cpp
   PlainXMLFormatter.h
)
if (HAVE_PARQUET)
   set(utils_iodevices_STAT_SRCS
      ${utils_iodevices_STAT_SRCS}
      ParquetFormatter.cpp
      ParquetFormatter.h
   )
endif()
add_library(utils_iodevices STATIC ${utils_iodevices_STAT_SRCS})
add_dependencies(utils_iodevices generate-version-h)
set_property(TARGET utils_iodevices PROPERTY PROJECT_LABEL "z_utils_iodevices")
target_link_libraries(utils_iodevices PUBLIC utils_common utils_options utils_xml foreign_tcpip
                      ${ZLIB_LIBRARIES} ${FMT_LIBRARY})
# PRIVATE keeps the link dependency but does not spread the C++20 requirement of Parquet to dependent libs
target_link_libraries(utils_iodevices PRIVATE ${PARQUET_LIBRARY})
