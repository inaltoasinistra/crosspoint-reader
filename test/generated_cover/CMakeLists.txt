add_executable(GeneratedCoverTest
  GeneratedCoverTest.cpp
  ${REPO_ROOT}/src/components/OpdsCover.cpp
  ${REPO_ROOT}/src/util/OpdsFilename.cpp
  ${REPO_ROOT}/src/util/StringUtils.cpp
  ${REPO_ROOT}/lib/Utf8/Utf8.cpp
)
target_include_directories(GeneratedCoverTest PRIVATE
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${REPO_ROOT}/src
  ${REPO_ROOT}/lib/Utf8
  ${REPO_ROOT}/freeink-sdk/libs/network/Opds/include
)
target_link_libraries(GeneratedCoverTest PRIVATE crosspoint_test_common GTest::gtest_main)
gtest_discover_tests(GeneratedCoverTest)
