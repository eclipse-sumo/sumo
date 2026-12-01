set(utils_common_STAT_SRCS
   Command.h
   FileBucket.cpp
   FileBucket.h
   FileHelpers.cpp
   FileHelpers.h
   IDSupplier.cpp
   IDSupplier.h
   LinearApproxHelpers.cpp
   LinearApproxHelpers.h
   MapMatcher.h
   MsgHandler.cpp
   MsgHandler.h
   MsgRetrievingFunction.h
   Named.h
   NamedObjectCont.h
   NamedRTree.h
   Parameterised.cpp
   Parameterised.h
   PolySolver.cpp
   PolySolver.h
   RandHelper.cpp
   RandHelper.h
   RGBColor.cpp
   RGBColor.h
   ScopedLocker.h
   SequentialStringBijection.h
   StaticCommand.h
   StdDefs.cpp
   StdDefs.h
   StringBijection.h
   StringTokenizer.cpp
   StringTokenizer.h
   StringUtils.cpp
   StringUtils.h
   SUMOTime.cpp
   SUMOTime.h
   SUMOVehicleClass.cpp
   SUMOVehicleClass.h
   SysUtils.cpp
   SysUtils.h
   ToString.h
   UtilExceptions.cpp
   UtilExceptions.h
   ValueRetriever.h
   ValueSource.h
   ValueTimeLine.h
   VectorHelper.h
   WrappingCommand.h
)

add_library(utils_common STATIC ${utils_common_STAT_SRCS})
set_property(TARGET utils_common PROPERTY PROJECT_LABEL "z_utils_common")
target_link_libraries(utils_common PUBLIC utils_iodevices
                      ${Intl_LIBRARIES} ${FMT_LIBRARY} ${FOX_LIBRARY} ${BOOST_LIBRARIES} ${CMAKE_DL_LIBS})
if (PPROF)
    target_link_libraries(utils_common PUBLIC profiler)
endif ()
