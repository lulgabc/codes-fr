"""Strict 4-operation schema for article-level legislative bill patches (Phase A4 / F5)."""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field


class RepealArticle(BaseModel):
    """Whole-article repeal operation (`L'article X est abrogé`)."""

    model_config = ConfigDict(extra="forbid")

    op_type: Literal["RepealArticle"] = "RepealArticle"
    op_id: str
    bill_article: str
    clause_ref: str
    target_code_raw: str
    target_article_raw: str
    norm_level: str
    canon_num: str
    raw_clause: str


class InsertArticle(BaseModel):
    """Whole-article insertion (`Après l'article X, est inséré un article Y ainsi rédigé`)."""

    model_config = ConfigDict(extra="forbid")

    op_type: Literal["InsertArticle"] = "InsertArticle"
    op_id: str
    bill_article: str
    clause_ref: str
    target_code_raw: str
    after_article_raw: str
    after_norm_level: str
    after_canon_num: str
    new_article_raw: str
    new_norm_level: str
    new_canon_num: str
    quoted_text: str
    raw_clause: str


class ReplaceArticle(BaseModel):
    """Whole-article replacement (`L'article X est remplacé par les dispositions suivantes`)."""

    model_config = ConfigDict(extra="forbid")

    op_type: Literal["ReplaceArticle"] = "ReplaceArticle"
    op_id: str
    bill_article: str
    clause_ref: str
    target_code_raw: str
    target_article_raw: str
    norm_level: str
    canon_num: str
    quoted_text: str
    raw_clause: str


UnparsedReason = Literal[
    "SUB_ARTICLE_EDIT",
    "STRUCTURAL_DIVISION_REPEAL",
    "STRUCTURAL_DIVISION_INSERTION",
    "ARTICLE_RENUMBERING",
    "HEADING_REPLACEMENT",
    "NON_CODIFIED_STATUTE",
    "EFFECTIVE_DATE_OR_TRANSITIONAL",
    "OTHER_UNPARSED",
]


class UnparsedClause(BaseModel):
    """Any clause outside deterministic whole-article operations; never guessed."""

    model_config = ConfigDict(extra="forbid")

    op_type: Literal["UnparsedClause"] = "UnparsedClause"
    op_id: str
    bill_article: str
    clause_ref: str
    target_code_raw: str | None = None
    reason: UnparsedReason
    raw_clause: str


BillOperation = Annotated[
    Union[RepealArticle, InsertArticle, ReplaceArticle, UnparsedClause],
    Field(discriminator="op_type"),
]


class ParsedBillPatch(BaseModel):
    """Top-level parsed patch bundle for a legislative bill slice."""

    model_config = ConfigDict(extra="forbid")

    bill_id: str
    source_url: str
    html_sha256: str
    selected_bill_articles: list[str]
    operations: list[BillOperation]
    summary_counts: dict[str, int | float | dict[str, int]]
