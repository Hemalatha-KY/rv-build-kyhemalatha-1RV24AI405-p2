# Assumptions – Rider COD Cash Reconciliation

The following assumptions are based on the observed records in `p2_expected_cod.csv` and `p2_collections.csv`. They are provisional reconciliation rules because the source data does not explain every mismatch.

## 1. Exact duplicate collection – SF3005

Collection rows 1 and 25 contain identical records: rider R1, shipment SF3005, amount ₹2,100, mode UPI, and the same timestamp.

**Assumption:** Count this payment only once in the provisional reconciliation total. Flag the second record as an exact duplicate, while retaining it in the original data for audit purposes.

## 2. Repeated collection with different timestamps – SF3009

Collection rows 13 and 23 both record rider R5 collecting ₹299 in cash for shipment SF3009, but at different times.

**Assumption:** Count the earliest recorded payment once provisionally and flag the later record for manual verification. The different timestamps mean that the second record cannot automatically be treated as an exact duplicate.

## 3. Different riders recorded for SF3007

The expected record assigns shipment SF3007 to rider R3 for ₹799. Collection records include ₹799 from R3 and a separate negative amount of ₹200 from R4.

**Assumption:** Match R3's ₹799 collection against the expected amount. Flag R4's negative ₹200 transaction separately. Do not combine amounts across riders to make the shipment appear reconciled.

## 4. Rider and amount mismatch – SF3022

The expected record assigns SF3022 to rider R3 for ₹299. The collection record shows rider R1 collecting ₹1,250.

**Assumption:** Flag the shipment for both rider mismatch and amount mismatch. Do not automatically transfer the collection to R3 or silently change the expected amount.

## 5. Under-collection – SF3003

The expected record for SF3003 is ₹499, while its collection record shows ₹399.

**Assumption:** Treat this as an under-collection of ₹100 and flag it for verification.

## 6. Missing collection – SF3023

SF3023 appears in the expected COD file but has no corresponding collection record.

**Assumption:** Mark it as a missing collection and show the expected amount as outstanding until verified.

## 7. Missing collection – SF3024

SF3024 appears in the expected COD file but has no corresponding collection record.

**Assumption:** Mark it as a missing collection and show the expected amount as outstanding until verified.

## 8. Zero-value shipment – SF3100

SF3100 appears in the expected COD file with an expected amount of ₹0 and has no collection record.

**Assumption:** Include the shipment in the reconciliation report, but classify it as a zero-value shipment rather than a financial shortfall.

## 9. Unexpected collection – SF3999

SF3999 appears in the collection file for rider R3 with an amount of ₹650, but it does not appear in the expected COD file.

**Assumption:** Flag it as an unexpected collection. Do not add it to expected COD or assign it to another shipment without verification.

---

**General reporting rule:** Preserve the original records. Show exceptions with their shipment IDs, recorded rider IDs, amounts, and reasons. Do not silently modify source data or treat an unresolved mismatch as a confirmed payment.