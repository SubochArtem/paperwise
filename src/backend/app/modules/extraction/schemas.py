from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.modules.extraction.domain import normalize_amount, normalize_rate


class DocType(StrEnum):
    INVOICE = "invoice"
    ACT = "act"
    UPD = "upd"
    WAYBILL = "waybill"
    OTHER = "other"


# Types extracted into the `Invoice` shape and run through validation.
FINANCIAL_TYPES = frozenset({DocType.INVOICE, DocType.ACT, DocType.UPD, DocType.WAYBILL})


Amount = Annotated[Decimal | None, BeforeValidator(normalize_amount)]
Rate = Annotated[Decimal | None, BeforeValidator(normalize_rate)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Party(_Model):
    name: str | None = None
    tax_id: str | None = None
    address: str | None = None
    bank_account: str | None = None


class InvoiceLine(_Model):
    description: str | None = None
    quantity: Amount = None
    unit: str | None = None
    unit_price: Amount = None
    net_amount: Amount = None
    vat_rate: Rate = None
    vat_amount: Amount = None
    gross_amount: Amount = None


class Invoice(_Model):
    number: str | None = None
    issue_date: date | None = None
    due_date: date | None = None
    currency: str | None = Field(default=None, max_length=3)
    supplier: Party = Field(default_factory=Party)
    buyer: Party = Field(default_factory=Party)
    lines: list[InvoiceLine] = Field(default_factory=list)
    net_total: Amount = None
    vat_total: Amount = None
    gross_total: Amount = None


class ExtractionOutput(_Model):
    doc_type: DocType
    invoice: Invoice | None = None
