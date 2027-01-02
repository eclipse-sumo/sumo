add_executable(testfontstash FontstashTest.cpp)
target_compile_definitions(testfontstash PRIVATE
    FONS_USE_FREETYPE_FALLBACK
    FALLBACK_FONT_FILE="${CMAKE_SOURCE_DIR}/docs/web/theme/fonts/glyphicons-halflings-regular.ttf")
setTestProperties(testfontstash Freetype::Freetype)
