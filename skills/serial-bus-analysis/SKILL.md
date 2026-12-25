---
name: serial-bus-analysis
description: Review already decoded I2C or SPI CSV observations from the user's own teaching sensor against its published read format. Use for "is the last I2C NACK expected?", "which SPI byte is latency data?" or "do these two saved readings represent the same count?". Not for live buses, raw waveform decoding, generating transactions or guessing undocumented protocols.
---

# Check decoded sensor frames against a published format

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only non-sensitive, offline CSV exports of the user's own educational sensor or the synthetic examples. This is a manual worksheet: do not access hardware, intercept third-party data, generate bus commands, replay traffic or examine secrets or protections. Ask for the author's documented, decoded read examples if the input is ambiguous.

## 1. Record the evidence before interpreting bytes

- Obtain the documented device revision, decoder settings, bus, data direction, word size, byte order, transaction boundaries and frame identifiers. Do not infer the mode or device identity by selecting whichever interpretation produces plausible numbers.
- Use the [fictional Lumen-Lab L2 specification](assets/lumen-l2.txt) only for the bundled exercise. It describes two views of an unsigned, big-endian light count. It is **not** a universal sensor protocol. Replace all device-specific assumptions with the user's published format for other data.
- Work from decoded rows, not a native analyzer project, raw voltages or edge times. Each example row represents one delimited transaction. Preserve missing cells as unavailable data, not zeros. Keep incomplete records and their reasons separate from valid measurements. Do not combine adjacent rows to repair a short frame.

## 2. Interpret I2C acknowledgments by phase

Use [i2c.csv](assets/i2c.csv). The NXP [I2C-bus specification, UM10204](https://www.nxp.com/docs/en/user-guide/UM10204.pdf) describes START/STOP, acknowledgment and 7-bit addressing. The teaching profile accepts only an isolated two-byte read:

1. Confirm a START, `direction = R`, a seven-bit address of hex `2A` and a STOP. Some decoders show an address octet including the direction bit instead. Only if the exporter explicitly uses that convention, separate bit zero from the upper seven address bits. Do not shift a field already labeled `address7_hex`. Combined transfers, repeated STARTs and ten-bit addresses require another worksheet.
2. Check `address_ack` before considering payload. An address NACK with empty data fields has no reading. Do not infer why the address was declined or treat it as a measured zero.
3. In this read, the sensor transmits data and the controller is the receiver. Expect the receiver to ACK byte 0 and NACK the final byte before STOP. This final NACK is normal completion, unlike a NACK at the address phase. A final ACK is not the documented termination for **this** two-byte profile; do not classify every ACK as success.
4. Only after framing matches, combine the two complete two-digit hex octets as `256 * data0 + data1`. Do not infer engineering units without a separately published scale.

## 3. Interpret SPI by the select interval

Use [spi.csv](assets/spi.csv). Consult the [Linux kernel SPI overview and clock modes](https://docs.kernel.org/spi/spi-summary.html#i-m-confused-what-are-these-four-spi-clock-modes) for mode terminology. The peripheral profile, not SPI itself, defines the transaction shape.

1. Require a complete active-low select interval, mode 0 (CPOL 0, CPHA 0), MSB-first, eight bits per word. The CSV flags state whether each select boundary was observed. Missing boundaries mean incomplete evidence. An incompatible mode label is reason to withhold a value, not to reverse bits until it looks right.
2. Require exactly three returned octets in `miso_hex`. For this revision only, the first octet is unspecified latency data; omit it regardless of whether it is `00` or `FF`. Combine octets 1 and 2, high byte first. Bit order within a word is separate from the order of words.
3. Do not import the I2C address or ACK rules into SPI. A valid length alone cannot establish correct clock phase, selected peripheral or sample timing.

## Example and verification

For “Does the final NACK invalidate my reading, and why is one SPI frame longer?”, classify frames A–C and P–R before looking at [expected.csv](assets/expected.csv). A and P contain `01 2C`, hence `1 * 256 + 44 = 300` counts. B has no acknowledged address. C ends with an unexpected final ACK. Q is incomplete and R declares a different mode. Report no numeric reading for those four rows.

Predict the held-out D and S values from the profile. D ends in the expected NACK; S has `FF` as its unspecified first octet. Both yield `00 80`, or 128 counts. Compare all eight decisions, including the empty count cells, to the answer key. Two matching numbers do not prove that two observations occurred at the same instant.

## Deliverable

Return the revision and decoder assumptions, then one row per frame with bus, frame ID, boundary evidence, accepted data positions, disposition and count if valid. State separately which fields came from the decoder and which interpretations came from the sensor document. If the address convention, mode or select boundaries are missing, request the corresponding saved metadata instead of asserting a hardware failure.
