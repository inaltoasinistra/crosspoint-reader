#include "OpdsCover.h"

#include <OpdsEntry.h>

#include "GeneratedCover.h"

uint32_t opdsCoverSeed(const OpdsEntry& book, OpdsFilenameFormat format) {
  // LCP fulfillment always saves to the locally composed destination.
  if (format != OpdsFilenameFormat::ServerFilename || book.lcpLicense) {
    return GeneratedCover::seedForKey(opdsBookFilename(book.author, book.title, format));
  }

  // Content-Disposition can override this prediction once the download starts.
  const auto name = opdsServerFilename("", book.href);
  if (!name.empty()) return GeneratedCover::seedForKey(name);
  return GeneratedCover::seedForKey(book.id.empty() ? book.href : book.id);
}
