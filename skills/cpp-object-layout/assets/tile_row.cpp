// Synthetic standard-layout record. Expectations are for the documented x64 sample only.
#include <stddef.h>
#include <stdint.h>

struct TileRow {
    uint8_t kind;
    uint32_t tile_id;
    uint16_t quantity;
};

static_assert(offsetof(TileRow, kind) == 0);
static_assert(offsetof(TileRow, tile_id) == 4);
static_assert(offsetof(TileRow, quantity) == 8);
static_assert(alignof(TileRow) == 4);
static_assert(sizeof(TileRow) == 12);
static_assert(sizeof(TileRow[2]) == 24);
