---
name: gpu-timestamp-intervals
description: Convert paired Vulkan GPU query timestamps into bounded nanosecond intervals on one queue. Use when valid bits wrap, results are unavailable, or a positive tick difference could hide full counter turns. Not for CPU spans, frame percentiles or cross-queue alignment.
---

# Bound a GPU interval before converting ticks

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work only with authorized local query and device-property exports. Never execute a capture, initialize a GPU, collect live data or connect to an engine. Record the device, queue family and index, frame, query pool generation, timestamp stages and result width. Reject mixed domains and reused query indices unless the pair identity is independently resolved.

## Preserve the clock contract

Read the Vulkan 1.3 definitions of [timestamp queries](https://registry.khronos.org/vulkan/specs/1.3-extensions/html/vkspec.html#queries-timestamps), [VkQueueFamilyProperties](https://docs.vulkan.org/refpages/latest/refpages/source/VkQueueFamilyProperties.html) and [VkPhysicalDeviceLimits](https://docs.vulkan.org/refpages/latest/refpages/source/VkPhysicalDeviceLimits.html). [wrap.json](assets/wrap.json) is a **local projection**, not raw query-pool memory or a vendor trace format.

- Use a single `queue` label and known ordered `begin`/`end` observations from that queue. Require full-width results, not truncated 32-bit reads. Copy the queue family's `timestampValidBits` (36–64 here; zero means unsupported) and device `timestampPeriod` in **nanoseconds per tick**, not frequency.
- Each endpoint has boolean `available` and an integer `value` already limited to the valid bits; unavailable values must be `null`. Do not substitute zero or infer availability from a nonzero value. Use a different table for another queue, period or counter reset.
- Set `maxElapsedTicks` to an independent **inclusive** upper bound common to each pair, or `null` if none is defensible. An external capture envelope must actually bracket GPU execution and include calibration uncertainty; CPU submission time or a target frame budget alone does not suffice.
- Use the sample's exact keys in UTF-8 JSON up to 2 MiB, 1–8192 uniquely labeled intervals, printable labels of 1–128 characters, a nonnegative uint64 bound or null and a decimal period `1e-12` to `1e12` with at most 24 coefficient digits. These are helper limits, not extra Vulkan requirements.

## Reproduce a counter crossing

Run the [helper](scripts/gpu_timestamp_intervals.py) from this directory with Python 3.11+ (standard library).

```bash
python -I -B scripts/gpu_timestamp_intervals.py assets/wrap.json
```

Exit 0 prints a single JSON report; an invalid clock, endpoint or schema gives exit 2, stderr only. A valid but inconclusive observation is a result, not a parsing error. Replace the argument to repeat.

1. Compute `M = 2^timestampValidBits` and `r = (end - begin) mod M`. Candidates are `r + kM` for nonnegative integer `k`. Without a bound the count is unknown; otherwise count zero if `r > bound`, else `1 + floor((bound-r)/M)`.
2. Only one candidate permits `elapsed_ns = r × timestampPeriod`. The CLI returns a decimal string at the supplied precision. No candidate means `inconsistent`; multiple or unbounded candidates mean `ambiguous`. A missing endpoint means `unavailable`. All three leave duration and crossing flag null.
3. For Depth, `M = 68719476736`, begin `68719476730`, end `10`. The residue is 16 ticks. With the supplied million-tick bound the next candidate cannot fit. Expect `crossed_zero = true`, `candidate_count = 1`, `elapsed_ns = "40"` at 2.5 ns/tick. Lighting spans 200 ticks or `"500"` ns. Copy has no available end.

## Independent check and report

Split Depth at zero: six ticks to the boundary and ten after it, not an extra tick for zero. Check an independently exported duration or bounded frame envelope, keeping stages fixed. Substitute [uncertain.json](assets/uncertain.json): `90 → 100` at 1.25 ns/tick allows both 10 and `68719476746` ticks. An increasing value alone does not justify a 12.5 ns duration.

Report pair identity, validity width, period and units, source of the bound, candidate count and remaining uncertainty. Do not sum overlapping spans, infer exclusive pass cost, compare raw CPU and GPU clocks or call the result frame latency. A unique modular duration still depends on valid query ordering, stage choice and an uninterrupted clock.
