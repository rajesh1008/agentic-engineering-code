# CAMT.053 field mapping

- `Stmt/Id` -> `statement_id`: unique per statement; use for idempotency
- `Stmt/Bal[Tp/CdOrPrtry/Cd='OPBD']/Amt` -> `opening_balance`: Decimal; currency in @Ccy
- `Stmt/Bal[Tp/CdOrPrtry/Cd='CLBD']/Amt` -> `closing_balance`: check total against this
- `Ntry/Amt` -> `amount`: always positive; sign from CdtDbtInd
- `Ntry/CdtDbtInd` -> `sign`: CRDT positive, DBIT negative
- `Ntry/ValDt/Dt` -> `value_date`: use this, not BookgDt
- `Ntry/BookgDt/Dt` -> `booking_date`: store but do not match on it
- `Ntry/NtryDtls/TxDtls/RmtInf/Ustrd` -> `description`: may be repeated; join with a space
- `Ntry/NtryDtls/TxDtls/Refs/EndToEndId` -> `reference`: NOTPROVIDED means empty
- `Ntry/AcctSvcrRef` -> `bank_reference`: unique per entry at most banks, not all
