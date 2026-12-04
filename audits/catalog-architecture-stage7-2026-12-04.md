# Architecture stage 7 — independent channel rules and visibility

The private rule schema is version 2. It contains independent channel rounding,
factors and explicit channel-specific exclusions. Existing TETOpt catalog policy
exclusions apply to the wholesale site, not automatically to designers.
A wholesale-excluded article must never be recreated there by an import.
If it is not also explicitly designer-excluded, send it to the independent
designer membership/price review queue; retain any pre-existing designer card
and prior valid price. No automatic reactivation or deletion on either site.

Each calculation now reads only the inputs needed by its own channel.
An invalid wholesale price does not block a valid designer price; an invalid
retail promotion does not block the valid wholesale calculation.
A missing or invalid ordinary retail reference requires review in both channels.
The shared-ID designer delta is still incomplete until independently mapped
against the actual designer catalog; designer-only items must be preserved.
No actual business rule values or private workbook data are committed.
