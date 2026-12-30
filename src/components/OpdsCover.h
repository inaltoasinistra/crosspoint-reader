#pragma once

#include "util/OpdsFilename.h"

struct OpdsEntry;

uint32_t opdsCoverSeed(const OpdsEntry& book, OpdsFilenameFormat format);
