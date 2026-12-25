---
name: usb-hid-report-analysis
description: Check the length, ID prefix and documented padding of saved USB HID input reports from the user's own teaching gamepad. Use for "why is my report one byte longer than the fields?", "is the ID part of the payload?" or "which bits are padding in this gamepad worksheet?". Requires a published layout and local hex examples, not descriptors from unknown hardware, keyboards or live USB data.
---

# Check the framing of a saved gamepad report

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only published input-report specifications and saved, non-sensitive examples from the user's own classroom gamepad or the synthetic fixture. Do not open devices, observe other people's data, handle keyboard input, replay reports or generate output or configuration commands. Do not investigate protections, secrets or vulnerabilities.

## 1. Establish exactly what was saved

1. Record the gamepad revision, report direction, selected ID and export convention. Require one complete **input** report per line for a single layout. USB packets, a raw descriptor and a host API buffer are not interchangeable. Stop if framing is ambiguous.
2. Distinguish an unnumbered report from a numbered one. A numbered report carries its nonzero ID once, outside the payload. Some APIs reserve a separate slot even without an ID; never assume a leading zero is an on-wire ID. Ask for a documented normalization rather than dropping the first byte on sight.
3. In the published layout, list the fields for this ID and direction in bit order. For each row add `Report Size * Report Count`, **including** constant padding. Do not round each field to a byte. Mark bits as required-zero only when the profile says so. A generic constant field does not by itself prove a required zero value.

See the USB-IF [HID class specification 1.11](https://www.usb.org/sites/default/files/hid1_11.pdf), particularly Main and Global items in section 6.2.2 and the report layouts in section 8. The [Linux HID report descriptor introduction](https://docs.kernel.org/hid/hidintro.html#parsing-hid-report-descriptors) illustrates size/count accounting. Use these for terminology, not as a replacement for the gamepad's layout.

## 2. Validate the transcript

Transcribe the published layout into the [JSON template](assets/gamepad.json). Set `report_id` to a decimal integer from 1 to 255, or `null` for a genuinely unnumbered report. Each `fields` entry has positive integer `size_bits` and `count`. Use `kind: data` for opaque bits and `kind: zero_pad` for required-zero bits. Start at payload bit 0, the least significant bit of its first octet. Include all final bits explicitly. The helper requires byte alignment and limits the payload to 4096 bytes. These are helper restrictions, not limits inferred from the device.

Run [usb_hid_report_analysis.py](scripts/usb_hid_report_analysis.py) from this skill folder with Python 3.11+ (standard library only). From another trusted directory, supply absolute paths. The second file contains plain ASCII hex pairs with optional whitespace between octets. No timestamps, `0x` prefixes, blank rows or comments. The helper reads regular files only, not USB hardware or raw descriptors.

```bash
python -I scripts/usb_hid_report_analysis.py assets/gamepad.json assets/reports.hex
```

Exit `0` emits one aggregate JSON report on stdout. Exit `2` emits a diagnostic on stderr without a partial result. Check length first, then the prefix, then the padding mask. A mismatch can reflect an export convention or revision mismatch; it is not evidence of faulty hardware. Never pad, truncate or reorder the observations to force agreement.

## Example and verification

For “Why does my three-byte layout occupy four bytes?”, use the [fictional StudyPad P1 specification](assets/studypad-p1.txt) and [saved examples](assets/reports.hex). Expect:

```json
{"report_id":5,"payload_bits":24,"payload_bytes":3,"report_bytes":4,"zero_pad_bits":3,"checked_reports":3}
```

Verify `5 * 1 + 1 * 3 + 2 * 8 = 24` payload bits. Add the single ID byte. Bits 5 through 7 of the first payload byte form mask `E0` (hex). The held-out last row has `1F` at that position; `1F AND E0 = 00`. A worksheet row with `20` there would fail the padding rule even at the right length. For an unnumbered layout, payload bit 0 belongs to byte 0, not byte 1.

## Deliverable

Return the profile revision, direction, ID convention, field-width arithmetic, padding ranges, command and checked count or first rejected line. Keep data bits opaque. State explicitly when the prefix convention or padding policy is unknown. Passing these checks does not identify control meanings, validate a descriptor or establish device behavior.
