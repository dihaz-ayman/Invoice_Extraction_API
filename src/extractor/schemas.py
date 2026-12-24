from typing import List, Optional, Literal
from pydantic import BaseModel, Field, model_validator,field_validator, computed_field


###################################################################
#### Modles for the High-Quality OCR-Ready Invoice PDFs dataset ###
###################################################################
TOL1 = 0.01

class Client1(BaseModel):
    name: Optional[str] = Field(
        default=None, description="Name of the client, buyer, or recipient (the bill-to party)."
    )
    address: Optional[str] = Field(
        default=None, description="Billing or mailing address of the client."
    )
    tax_id: Optional[str] = Field(
        default=None, description="Tax identification number of the client."
    )

class Seller1(BaseModel):
    name: Optional[str] = Field(
        default=None, description="Name of the seller, vendor, or issuing company."
    )
    address: Optional[str] = Field(
        default=None, description="Business or mailing address of the seller."
    )
    tax_id: Optional[str] = Field(
        default=None, description="Tax identification number of the seller."
    )
    gstin: Optional[str] = Field(
        default=None,
        description="Goods and Services Tax Identification Number (GSTIN) of the seller, if applicable.",
    )

class Item1(BaseModel):
    item_no: Optional[int] = Field(
        default=None, ge=1,
        description="Position of the item in the list, as an integer (1, 2, 3), without a trailing dot.",
    )
    description: Optional[str] = Field(
        default=None, description="Name or description of the item."
    )
    quantity: Optional[float] = Field(
        default=None, ge=0,
        description="Quantity of the item as a plain number, without thousands separators.",
    )
    unit_measure: Optional[str] = Field(
        default=None, description="Unit of measure of the quantity (e.g. pcs, kg, box)."
    )
    net_price: Optional[float] = Field(
        default=None, ge=0.0,
        description=(
            "Net unit price before VAT, as a plain number: no thousands separators "
            "and no currency symbol, with '.' as the decimal point (74120.00, not '74,120.00')."
        ),
    )
    net_worth: Optional[float] = Field(
        default=None, ge=0.0,
        description=(
            "Net line amount before VAT (quantity * net_price), as a plain number "
            "with no thousands separators or currency symbol."
        ),
    )
    vat_pct: Optional[float] = Field(
        default=None, ge=0.0, le=100.0,
        description="VAT rate applied to the item as a plain number without the % sign (10, not '10%').",
    )
    gross_worth: Optional[float] = Field(
        default=None, ge=0.0,
        description=(
            "Gross line total including VAT (net_worth * (1 + vat_pct/100)), as a plain "
            "number with no thousands separators or currency symbol."
        ),
    )

    def _calc_net_worth(self) -> Optional[float]:
        if self.quantity is None or self.net_price is None:
            return None
        return float(self.quantity) * float(self.net_price)

    def _calc_gross_worth(self, net: Optional[float]) -> Optional[float]:
        if net is None:
            return None
        rate = self.vat_pct if self.vat_pct is not None else 0.0
        return net * (1.0 + rate / 100.0)

    @model_validator(mode="after")
    def resolve_and_validate_totals(self) -> "Item1":
        label = self.description or "unnamed item"
        expected_net = self._calc_net_worth()

        # 1. Resolve or validate net_worth
        if expected_net is not None:
            if self.net_worth is not None:
                if abs(self.net_worth - expected_net) > TOL1:
                    raise ValueError(
                        f"[{label}] net_worth={self.net_worth} does not match quantity * net_price "
                        f"({self.quantity} * {self.net_price} = {expected_net:.2f}). Re-check "
                        f"quantity, net_price, and net_worth in the document."
                    )
            else:
                self.net_worth = expected_net

        # 2. Resolve or validate gross_worth
        net_for_total = expected_net if expected_net is not None else self.net_worth
        expected_gross = self._calc_gross_worth(net_for_total)

        if expected_gross is not None:
            if self.gross_worth is not None:
                if abs(self.gross_worth - expected_gross) > TOL1:
                    vat_display = self.vat_pct if self.vat_pct is not None else 0.0
                    raise ValueError(
                        f"[{label}] gross_worth={self.gross_worth} does not match net_worth * (1 + vat_pct/100) "
                        f"using net={net_for_total:.2f} and vat_pct={vat_display} (expected {expected_gross:.2f}). "
                        f"Re-check quantity, net_price, vat_pct, net_worth, and gross_worth in the document."
                    )
            else:
                self.gross_worth = expected_gross

        return self

class Summary1(BaseModel):
    vat_pct: Optional[float] = Field(
        default=None, ge=0.0, le=100.0,
        description=(
            "VAT rate in the summary as a plain number without the % sign (10, not '10%'). "
            "Null if the invoice uses several rates."
        ),
    )
    net_worth: Optional[float] = Field(
        default=None, ge=0.0,
        description="Total net amount before VAT, as a plain number with no thousands separators or currency symbol.",
    )
    vat_amount: Optional[float] = Field(
        default=None, ge=0.0,
        description="Total VAT amount, as a plain number with no thousands separators or currency symbol.",
    )
    gross_worth: Optional[float] = Field(
        default=None, ge=0.0,
        description="Total gross amount including VAT, as a plain number with no thousands separators or currency symbol.",
    )
    total_net_worth: Optional[str] = Field(
        default=None,
        description="Total net amount exactly as printed, with the currency code (e.g. 'INR 1,676,976.00').",
    )
    total_vat: Optional[str] = Field(
        default=None,
        description="Total VAT exactly as printed, with the currency code (e.g. 'INR 167,697.60').",
    )
    total_gross_worth: Optional[str] = Field(
        default=None,
        description="Final gross total exactly as printed, with the currency code (e.g. 'INR 1,844,673.60').",
    )

    @model_validator(mode="after")
    def check_summary(self) -> "Summary1":
        # net_worth + vat_amount == gross_worth
        if None not in (self.net_worth, self.vat_amount, self.gross_worth):
            expected = self.net_worth + self.vat_amount
            if abs(self.gross_worth - expected) > TOL1:
                raise ValueError(
                    f"summary gross_worth={self.gross_worth:.2f} does not equal net_worth + vat_amount "
                    f"({self.net_worth:.2f} + {self.vat_amount:.2f} = {expected:.2f}). "
                    f"Re-check the summary figures in the document."
                )

        # vat_amount == net_worth * vat_pct / 100 (only when a single rate is given)
        if None not in (self.net_worth, self.vat_amount, self.vat_pct):
            expected = self.net_worth * self.vat_pct / 100.0
            if abs(self.vat_amount - expected) > TOL1:
                raise ValueError(
                    f"summary vat_amount={self.vat_amount:.2f} does not match net_worth * vat_pct "
                    f"({self.net_worth:.2f} * {self.vat_pct}% = {expected:.2f}). "
                    f"Re-check vat_pct and vat_amount in the document."
                )
        return self

class Invoice1(BaseModel):
    invoice_no: Optional[str] = Field(
        default=None, description="Unique identifier (number) of the invoice."
    )
    date_of_issue: Optional[str] = Field(
        default=None, description="Date the invoice was issued (e.g., YYYY-MM-DD)."
    )
    seller: Optional[Seller1] = Field(
        default=None, description="Details of the seller or issuing company."
    )
    client: Optional[Client1] = Field(
        default=None, description="Details of the client or recipient."
    )
    currency: Optional[str] = Field(
        default=None, description="Currency code (e.g., USD, EUR, MAD, INR)."
    )
    items: Optional[List[Item1]] = Field(
        default=None, description="Line items listed on the invoice, in table order."
    )
    summary: Optional[Summary1] = Field(
        default=None, description="Totals block of the invoice (net, VAT, gross)."
    )

    @model_validator(mode="after")
    def check_arithmetics(self) -> "Invoice1":
        inv_label = self.invoice_no or "invoice"
        if not (self.items and self.summary):
            return self

        s = self.summary

        # 1. summary gross_worth vs sum of item gross_worth
        if s.gross_worth is not None:
            grosses = [i.gross_worth for i in self.items]
            if all(g is not None for g in grosses):
                expected = sum(grosses)
                if abs(s.gross_worth - expected) > TOL1:
                    raise ValueError(
                        f"[{inv_label}] summary gross_worth={s.gross_worth:.2f} does not match the sum of "
                        f"item gross_worth values ({expected:.2f}). Re-check the summary and each item's "
                        f"quantity, net_price, vat_pct, net_worth, and gross_worth in the document."
                    )

        # 2. summary net_worth vs sum of item net_worth
        if s.net_worth is not None:
            nets = [i.net_worth for i in self.items]
            if all(n is not None for n in nets):
                expected = sum(nets)
                if abs(s.net_worth - expected) > TOL1:
                    raise ValueError(
                        f"[{inv_label}] summary net_worth={s.net_worth:.2f} does not match the sum of "
                        f"item net_worth values ({expected:.2f}). Re-check the summary and each item's "
                        f"net_worth, quantity, or net_price in the document."
                    )
        return self

############################################################
#### Modles for the invoice-extraction-benchmark dataset ###
############################################################

TOL = 0.02  # tolerance (in currency units) for rounding differences
EPS = 1e-9  # guards against float noise at the tolerance boundary


class Item2(BaseModel):
    description: Optional[str] = Field(
        default=None,
        description=(
            "Text of one row of the item table exactly as printed (a product, a "
            "service, or a charge or discount printed as a table row). If the row's "
            "text wraps over several printed lines, join it into one string. Do not "
            "include quantity, unit price, VAT or amount columns in this text. Not a "
            "heading, note or anything from the totals block. Null if the row has "
            "no text."
        ),
    )
    amount: Optional[float] = Field(
        default=None,
        description=(
            "The row total (the extended amount for the whole row, not the unit "
            "price or the quantity) as a plain number: no currency symbol, no "
            "thousands separator, '.' as the decimal point (convert '1.234,56' to "
            "1234.56). If the table prints both a pre-tax and a tax-inclusive "
            "amount per row, use the pre-tax one. Use the sign printed on the "
            "document (brackets, a minus sign or a 'CR' suffix mean negative); "
            "discounts are negative. On dual-currency invoices, use the figure in "
            "the currency of the amount-payable box, not the other currency "
            "column. On percentage lines (a rate column with a base value in the "
            "quantity column), use the resulting charge, not the base. Null if no "
            "amount is printed for the row."
        ),
    )


class Adjustment(BaseModel):
    description: Optional[str] = Field(default=None, description="Label as printed.")
    amount: float = Field(
        description="Printed amount as a plain number, keeping its sign "
        "(discounts and credits are negative)."
    )


class Invoice2(BaseModel):
    # NOTE: the benchmark scorer reads the key "line_items" (not "lines_items").
    # Field names match the benchmark's predictions format. Field ORDER matters:
    # the LLM generates fields top to bottom, so total and tax come before the
    # subtotal that depends on them.

    vendor_name: Optional[str] = Field(
        default=None,
        description=(
            "Name of the supplier/seller who issued the document (the party being "
            "paid), as printed in the letterhead, header or banner, including the "
            "legal form (Pty Ltd, LLC, GmbH, Limited...). Not the customer / "
            "bill-to / ship-to party and not the bank or carrier named in payment "
            "details."
        ),
    )
    invoice_number: Optional[str] = Field(
        default=None,
        description=(
            "The document's own invoice or credit note number, without a label "
            "such as 'Invoice No:' or '#'. Do NOT use an order number, PO number, "
            "delivery note number, trip/load number or 'Supplier Inv No' here, even "
            "if it is printed next to the invoice number in the same format. "
            "Null if the document prints no invoice number of its own. "
            "Null for supplier statements without one."
        ),
    )
    invoice_date: Optional[str] = Field(
        default=None,
        description=(
            "Date the document was issued, in ISO format YYYY-MM-DD. Month names "
            "('27 Aug 2025', 'August 27, 2025') are unambiguous; dates written with "
            "dots ('27.08.2025') are day first. For numeric dates with '/' or '-': "
            "if the first number is above 12 it is the day; if the second number is "
            "above 12 the date is month first; if both are 12 or below, read it "
            "month first only when the invoice is clearly American (USD with a US "
            "address, state and ZIP code), otherwise day first (UK, EU, South "
            "African, Namibian). Two-digit years are 20YY. Use the date of issue "
            "('Invoice date', 'Date', 'Issued'), not the due date, order date, "
            "delivery date or a period start/end. Null if absent."
        ),
    )
    due_date: Optional[str] = Field(
        default=None,
        description=(
            "Payment due date in ISO format YYYY-MM-DD (same reading rules as "
            "invoice_date), only if a due date is explicitly printed as a date. "
            "Never calculate it from payment terms such as 'Net 30' or '30 days'. "
            "Null if no due date is printed."
        ),
    )
    currency: Optional[str] = Field(
        default=None,
        description=(
            "ISO 4217 code of the currency the invoice is payable in (USD, EUR, "
            "GBP, ZAR, NAD, ZMW...). Convert symbols to codes ('R' is ZAR, '£' is "
            "GBP, '€' is EUR). On dual-currency invoices, use the currency of the "
            "amount-payable box, not the currency of the line prices. A bare '$' "
            "is USD unless the document indicates another country's dollar (a "
            "Namibian invoice means NAD). Null only if no code, symbol or country "
            "clue identifies the currency."
        ),
    )
    document_type: Optional[Literal["invoice", "credit_note", "other"]] = Field(
        default=None,
        description=(
            "'invoice' for a bill or tax invoice; 'credit_note' for credit notes "
            "in any wording or layout ('Credit Note', 'Nota de Crédito', 'NdC', "
            "amounts in brackets, a 'CR' suffix, 'R -1 234,56', or even no minus "
            "signs at all but titled as a credit); 'other' for anything that is "
            "not a bill, such as a supplier statement of account."
        ),
    )
    total_amount: Optional[float] = Field(
        default=None,
        description=(
            "Final gross amount of the document including tax, as a positive "
            "number, in the payable currency (use the amount-payable box on "
            "dual-currency invoices). Do NOT deduct withholding tax, earlier "
            "payments or previous balances, even if they are printed below the "
            "total. Credit notes: magnitude only (the sign is expressed by "
            "document_type). Null for supplier statements."
        ),
    )
    tax: Optional[float] = Field(
        default=None,
        description=(
            "Total tax (VAT/GST/sales tax) AMOUNT in currency units, not the "
            "percentage rate, summed across all tax lines or per-line VAT "
            "columns, as a positive number. Use 0 for zero-rated or exempt "
            "documents that print a zero tax line; null if no tax information is "
            "printed. Do not count withholding tax. Credit notes: magnitude only."
        ),
    )
    subtotal: Optional[float] = Field(
        default=None,
        description=(
            "Net subtotal BEFORE tax (VAT/GST/sales tax), as a positive number in "
            "the payable currency. Normally the printed pre-tax figure, copied "
            "unchanged even if it looks wrong. Exception for VAT-inclusive "
            "layouts: if only gross figures are printed, or the 'Sub Total' equals "
            "the final total while a non-zero tax is printed, use total_amount "
            "minus tax. Otherwise null if no subtotal is printed."
        ),
    )
    line_items: Optional[list[Item2]] = Field(
        default=None,
        description=(
            "All rows of the item table in order, across every page (rows may "
            "continue over pages). Charges (shipping, freight, fuel surcharge, "
            "accessorials, disbursements, fees) and discounts (negative) belong "
            "here only when printed as rows of the item table. Those printed in "
            "the totals block go in adjustments instead. Do not include column "
            "headers, section headings, notes, payment terms, bank details, "
            "subtotal, VAT/tax, total, withholding, 'carried forward' or 'brought "
            "forward' rows. If the file contains several separate invoices, list "
            "only the rows of the FIRST invoice. Null if the document has no line "
            "items (for example a supplier statement)."
        ),
    )
    adjustments: Optional[list[Adjustment]] = Field(
        default_factory=list,
        description=(
            "Charges, discounts and credits printed in the totals block that are "
            "part of total_amount (shipping, S&H, freight, delivery, handling, "
            "service charge, surcharge, discount, promo, credit applied). Not tax, "
            "subtotal, total, withholding, payments or balances. Never repeat a "
            "row already in line_items. Empty list if none."
        ),
    )
    flagged: Optional[bool] = Field(
        default=False,
        description=(
            "True if the file contains several separate invoices "
            "(extract the first invoice only). Otherwise false. "
            "Do NOT check arithmetic inconsistencies or flag incorrect totals. "
            "The application performs arithmetic validation and updates this field."
        ),
    )
    references: Optional[list[str]] = Field(
        default_factory=list,
        description=(
            "Operational reference numbers printed on the document, such as trip, "
            "load, truck, container or shipment references, and a 'Supplier Inv "
            "No'. Do not repeat the invoice number here. Empty list if none."
        ),
    )

    # ---- cleaning (runs before type validation) -------------------------
    @field_validator("subtotal", "tax", "total_amount", mode="before")
    @classmethod
    def _magnitude(cls, v):
        """Header amounts are magnitudes. A negative value (credit note, brackets)
        must not crash validation or lose the document."""
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return abs(v)
        return v

    @field_validator("references", "adjustments", mode="before")
    @classmethod
    def _no_null_lists(cls, v):
        return [] if v is None else v

    # ---- arithmetic -------------------------------------------------------
    def arithmetic_problems(self) -> list[str]:
        problems: list[str] = []

        # 1. subtotal + tax (+ totals-block adjustments) == total
        if None not in (self.subtotal, self.tax, self.total_amount):
            base = self.subtotal + self.tax
            adj = sum(a.amount for a in self.adjustments or [])
            # Without adjustments too: the subtotal may already include them.
            options = [base, base + adj]
            if self.document_type == "credit_note":
                options.append(base - adj)  # signs may be printed either way
            if all(abs(round(o, 2) - self.total_amount) > TOL + EPS for o in options):
                problems.append(
                    f"subtotal ({self.subtotal}) + tax ({self.tax}) + adjustments "
                    f"({round(adj, 2)}) does not give total {self.total_amount}"
                )

        # 2. sum of lines == subtotal (or total on VAT-inclusive layouts)
        if self.line_items:
            amounts = [l.amount for l in self.line_items]
            if None not in amounts:  # skip when a line has no amount
                lines_sum = abs(round(sum(amounts), 2))  # abs: credit notes
                targets = [t for t in (self.subtotal, self.total_amount) if t is not None]
                if targets and all(abs(lines_sum - t) > TOL + EPS for t in targets):
                    problems.append(
                        f"lines sum to {lines_sum}, matching neither subtotal "
                        f"({self.subtotal}) nor total ({self.total_amount})"
                    )
        return problems

    @model_validator(mode="after")
    def repair_and_flag(self) -> "Invoice2":
        """
        Derive subtotal when necessary, following the benchmark's rules.

        1. Preserve an explicitly printed subtotal.
        2. If the printed subtotal equals the gross total and tax is non-zero,
        interpret it as a VAT-inclusive subtotal and derive the net amount.
        3. If subtotal is missing and all line amounts are available:
        - If lines sum to the gross total, treat them as VAT-inclusive.
        - Otherwise, use the sum of line amounts.
        4. If line amounts are unavailable, derive subtotal from total - tax
        when both are available.
        5. Flag arithmetic inconsistencies without correcting printed values.
        """

        # --------------------------------------------------
        # 1. Handle a printed subtotal equal to gross total
        # --------------------------------------------------
        if (
            self.subtotal is not None
            and self.total_amount is not None
            and self.tax is not None
            and self.tax > TOL
            and abs(self.subtotal - self.total_amount) <= TOL + EPS
        ):
            candidate = round(self.total_amount - self.tax, 2)

            if candidate >= 0:
                self.subtotal = candidate

        # --------------------------------------------------
        # 2. Derive a missing subtotal
        # --------------------------------------------------
        if self.subtotal is None:

            # Check whether every line has an amount.
            amounts = (
                [item.amount for item in self.line_items]
                if self.line_items
                else []
            )

            if amounts and all(amount is not None for amount in amounts):

                lines_sum = abs(round(sum(amounts), 2))

                # VAT-inclusive layout:
                # Gross line amounts already equal the final gross total.
                if (
                    self.total_amount is not None
                    and self.tax is not None
                    and self.tax > TOL
                    and abs(lines_sum - self.total_amount) <= TOL + EPS
                ):
                    candidate = round(lines_sum - self.tax, 2)

                    if candidate >= 0:
                        self.subtotal = candidate

                else:
                    # VAT-exclusive layout (or no evidence of VAT inclusion):
                    # The lines represent the net subtotal.
                    self.subtotal = lines_sum

            # --------------------------------------------------
            # 3. Fallback when line amounts are unavailable
            # --------------------------------------------------
            elif (
                self.total_amount is not None
                and self.tax is not None
            ):
                candidate = round(self.total_amount - self.tax, 2)

                if candidate >= 0:
                    self.subtotal = candidate

        # --------------------------------------------------
        # 4. Preserve LLM's multi-invoice flag and add
        #    arithmetic inconsistency detection.
        # --------------------------------------------------
        self.flagged = (
            bool(self.flagged)
            or bool(self.arithmetic_problems())
        )

        return self