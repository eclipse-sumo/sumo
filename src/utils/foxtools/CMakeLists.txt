set(utils_foxtools_STAT_SRCS
   fxexdefs.h
   fxheader.h
   MFXBaseObject.cpp
   MFXBaseObject.h
   MFXDynamicLabel.cpp
   MFXDynamicLabel.h
   MFXImageHelper.cpp
   MFXImageHelper.h
   MFXInterThreadEventClient.h
   MFXListIcon.cpp
   MFXListIcon.h
   MFXListIconItem.cpp
   MFXListIconItem.h
   MFXMenuCheckIcon.cpp
   MFXMenuCheckIcon.h
   MFXMenuHeader.cpp
   MFXMenuHeader.h
   MFXRealSpinner.cpp
   MFXRealSpinner.h
   MFXRecentNetworks.cpp
   MFXRecentNetworks.h
   MFXSingleEventThread.cpp
   MFXSingleEventThread.h
   MFXSynchQue.h
   MFXSynchSet.h
   MFXThreadEvent.cpp
   MFXThreadEvent.h
   MFXUtils.cpp
   MFXUtils.h
   MFXWorkerThread.h
   MFXOptionalLock.h
   MFXLock.h
   MsgHandlerSynchronized.h
)

add_library(utils_foxtools STATIC ${utils_foxtools_STAT_SRCS})
set_property(TARGET utils_foxtools PROPERTY PROJECT_LABEL "z_utils_foxtools")
target_link_libraries(utils_foxtools PUBLIC utils_common)
