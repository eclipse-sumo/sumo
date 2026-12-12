/****************************************************************************/
// Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
// Copyright (C) 2001-2026 German Aerospace Center (DLR) and others.
// This program and the accompanying materials are made available under the
// terms of the Eclipse Public License 2.0 which is available at
// https://www.eclipse.org/legal/epl-2.0/
// This Source Code may also be made available under the following Secondary
// Licenses when the conditions for such availability set forth in the Eclipse
// Public License 2.0 are satisfied: GNU General Public License, version 2
// or later which is available at
// https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
// SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later
/****************************************************************************/
/// @file    FontstashTest.cpp
///
// Tests map label glyph fallback
/****************************************************************************/
#include <config.h>

#include <cstdlib>
#include <fstream>
#include <memory>
#include <gtest/gtest.h>
#define FONTSTASH_IMPLEMENTATION
#ifdef _MSC_VER
#pragma warning(disable: 4505 5219 5262)
#endif
#if __GNUC__ > 3
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#endif
#include <foreign/fontstash/fontstash.h>
#if __GNUC__ > 3
#pragma GCC diagnostic pop
#endif
#include <utils/gui/div/Roboto.h>


TEST(Fontstash, AddsMissingMapGlyph) {
    FONSparams params{};
    params.width = params.height = 256;
    params.flags = FONS_ZERO_TOPLEFT;
    std::unique_ptr<FONScontext, decltype(&fonsDeleteInternal)> context(fonsCreateInternal(&params), fonsDeleteInternal);
    ASSERT_NE(context, nullptr);

    // U+231B is available in the existing Glyphicons font.
    constexpr unsigned int codepoint = 0x231b;
    const int base = fonsAddFontMem(context.get(), "Roboto", data_font_Roboto_Medium_ttf, data_font_Roboto_Medium_ttf_len, 0);
    ASSERT_NE(base, FONS_INVALID);
    EXPECT_EQ(fons__tt_getGlyphIndex(&context->fonts[base]->font, codepoint), 0);

    std::ifstream file(FALLBACK_FONT_FILE, std::ios::binary | std::ios::ate);
    const std::streamoff size = file.tellg();
    ASSERT_GT(size, 0);
    file.seekg(0);
    std::unique_ptr<unsigned char, decltype(&std::free)> bytes(
        static_cast<unsigned char*>(std::malloc(static_cast<size_t>(size))), std::free);
    ASSERT_NE(bytes, nullptr);
    ASSERT_TRUE(file.read(reinterpret_cast<char*>(bytes.get()), size));
    const int fallback = fonsAddFallbackFontMem(context.get(), "Glyphicons", bytes.release(), static_cast<int>(size));
    ASSERT_NE(fallback, FONS_INVALID);
    ASSERT_TRUE(fonsAddFallbackFont(context.get(), base, fallback));

    const auto* glyph = fons__getGlyph(context.get(), context->fonts[base], codepoint, 500, 0);
    ASSERT_NE(glyph, nullptr);
    EXPECT_LT(glyph->index, -1);
    const auto* latin = fons__getGlyph(context.get(), context->fonts[base], 'A', 500, 0);
    ASSERT_NE(latin, nullptr);
    EXPECT_EQ(latin->index, fons__tt_getGlyphIndex(&context->fonts[base]->font, 'A'));

    int pixels = 0;
    for (int y = glyph->y0; y < glyph->y1; ++y) {
        for (int x = glyph->x0; x < glyph->x1; ++x) {
            pixels += context->texData[y * params.width + x] != 0;
        }
    }
    EXPECT_GT(pixels, 0);
}
