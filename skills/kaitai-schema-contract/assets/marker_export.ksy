meta:
  id: marker_export
  endian: le
  title: Synthetic map marker export, revision 1
seq:
  - id: magic
    contents: [0x4d, 0x4b]
  - id: version
    type: u1
    valid: 1
  - id: len_entries
    type: u2
    valid:
      max: 4096
  - id: entries
    type: entry_section
    size: len_entries
  - id: footer
    contents: [0x45, 0x4e, 0x44]
types:
  entry_section:
    seq:
      - id: records
        type: marker_record
        repeat: eos
  marker_record:
    seq:
      - id: tag
        type: u1
      - id: len_payload
        type: u1
      - id: payload
        size: len_payload
