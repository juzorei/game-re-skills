// Synthetic compile-only fixture. Exercise domain: 0..8 slots, 0..5 chain steps.
constexpr int reward(int slots, int chain) noexcept {
    return slots * 5 + (chain >= 3 ? 12 : 0);
}

static_assert(reward(0, 0) == 0);
static_assert(reward(8, 2) == 40);
static_assert(reward(8, 3) == 52);
static_assert(reward(3, 5) == 27);

extern "C" int round_reward(int slots, int chain) noexcept {
    return reward(slots, chain);
}
