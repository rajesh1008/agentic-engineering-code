# matching/spec/matching_rules.feature  (Kestrel Ledger, fictional)
# Spec-Version: 2.0.0   Owner: Tom Whitlock   Reviewers: Priyanka, Anjali
# Amounts are in the customer's currency with two decimals. Accounts: 7820 Bank Charges, 2240 TDS Receivable.
# Precedence when more than one rule could apply: MR-01, MR-03, MR-02, MR-04, then MR-05 or MR-06 (see D-05).

Rule: MR-01 A payment whose reference names an open invoice, for exactly its outstanding amount, settles that invoice

  Scenario: MR-01a exact referenced payment
    Given customer "C0412" in GBP with charge_limit 15.00
    And open invoice "INV-20417" for 4823.00 dated 2027-01-11
    When a payment of 4823.00 arrives with reference "Halden INV-20417"
    Then "INV-20417" receives 4823.00
    And no adjustments are posted
    And unapplied is 0.00

Rule: MR-02 A referenced payment short by no more than the customer's charge limit settles the invoice; the shortfall is a bank charge

  Scenario: MR-02a short by a bank charge within the limit
    Given customer "C0412" in GBP with charge_limit 15.00
    And open invoice "INV-20417" for 4823.00 dated 2027-01-11
    When a payment of 4810.50 arrives with reference "INV-20417"
    Then "INV-20417" receives 4810.50
    And an adjustment of 12.50 is posted to 7820 against "INV-20417"
    And unapplied is 0.00

  Scenario: MR-02b short by more than the limit is a part payment, not a charge
    Given customer "C0412" in GBP with charge_limit 15.00
    And open invoice "INV-20417" for 4823.00 dated 2027-01-11
    When a payment of 4783.00 arrives with reference "INV-20417"
    Then "INV-20417" receives 4783.00
    And no adjustments are posted
    And unapplied is 0.00

Rule: MR-03 For a customer who deducts TDS, a referenced payment equal to the outstanding amount less TDS settles the invoice; the TDS is posted to 2240

  Scenario: MR-03a 2% TDS on a GST invoice
    Given customer "C0877" in INR with charge_limit 500.00 and tds_rate 2%
    And open invoice "INV-31001" for 118000.00 with pre_tax 100000.00 dated 2027-01-10
    When a payment of 116000.00 arrives with reference "INV-31001"
    Then "INV-31001" receives 116000.00
    And an adjustment of 2000.00 is posted to 2240 against "INV-31001"
    And unapplied is 0.00

  Scenario: MR-03b 10% TDS on professional fees
    Given customer "C0877" in INR with charge_limit 500.00 and tds_rate 10%
    And open invoice "INV-31007" for 59000.00 with pre_tax 50000.00 dated 2027-01-18
    When a payment of 54000.00 arrives with reference "INV-31007"
    Then "INV-31007" receives 54000.00
    And an adjustment of 5000.00 is posted to 2240 against "INV-31007"
    And unapplied is 0.00

  Scenario: MR-03c TDS that is not a whole number of rupees
    Given customer "C0877" in INR with charge_limit 500.00 and tds_rate 2%
    And open invoice "INV-31012" for 14567.10 with pre_tax 12345.00 dated 2027-01-25
    When a payment of 14320.10 arrives with reference "INV-31012"
    Then "INV-31012" receives 14320.10
    And an adjustment of 247.00 is posted to 2240 against "INV-31012"
    And unapplied is 0.00

Rule: MR-04 An unreferenced payment equal to the outstanding amount of exactly one open invoice settles it; if more than one matches, hold

  Scenario: MR-04a one invoice matches the amount
    Given customer "C0412" in GBP with charge_limit 15.00
    And open invoice "INV-20402" for 960.00 dated 2027-01-04
    And open invoice "INV-20433" for 1200.00 dated 2027-01-19
    When a payment of 1200.00 arrives with reference "BACS PAYMENT"
    Then "INV-20433" receives 1200.00
    And unapplied is 0.00

  Scenario: MR-04b two invoices match the amount
    Given customer "C0412" in GBP with charge_limit 15.00
    And open invoice "INV-20433" for 1200.00 dated 2027-01-19
    And open invoice "INV-20440" for 1200.00 dated 2027-01-26
    When a payment of 1200.00 arrives with reference "BACS PAYMENT"
    Then the payment is held as "ambiguous"

Rule: MR-05 Any other unreferenced payment settles open invoices oldest first and never allocates more than an invoice's outstanding amount

  Scenario: MR-05a part payment across two invoices
    Given customer "C0412" in GBP with charge_limit 15.00
    And open invoice "INV-20402" for 1000.00 dated 2027-01-05
    And open invoice "INV-20433" for 2500.00 dated 2027-01-20
    When a payment of 1800.00 arrives with reference "ON ACCOUNT"
    Then "INV-20402" receives 1000.00
    And "INV-20433" receives 800.00
    And unapplied is 0.00

Rule: MR-06 Money left after every eligible invoice is settled is unapplied cash on the customer's account, never an adjustment

  Scenario: MR-06a referenced overpayment
    Given customer "C0412" in GBP with charge_limit 15.00
    And open invoice "INV-20402" for 1000.00 dated 2027-01-05
    When a payment of 1050.00 arrives with reference "INV-20402"
    Then "INV-20402" receives 1000.00
    And no adjustments are posted
    And unapplied is 50.00
