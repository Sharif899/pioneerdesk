"""Request and response models for PioneerDesk."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    """One question about Pi."""

    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="The Pioneer's question, in any language.",
    )
    use_judge: bool = Field(
        default=True,
        description=(
            "True (default): the Gemini judge composes the answer from "
            "the retrieved entries. False: the offline extractive "
            "answer, the top entry's own words plus its source."
        ),
    )


class AskResponse(BaseModel):
    """One grounded answer, or an honest refusal."""

    answer: str
    sources: list[str] = Field(
        default_factory=list,
        description="Official source URLs behind the answer.",
    )
    grounded: bool = Field(
        ...,
        description="False only when the answer is 'I don't know'.",
    )
    method: str = Field(
        ...,
        description="'judge', 'extractive', 'refusal' or 'safety'.",
    )
    language: str = Field(..., description="'en', 'yo' or 'pcm'.")
    entries: list[str] = Field(
        default_factory=list,
        description="Knowledge base entries the answer came from.",
    )


class CheckRequest(BaseModel):
    """One pasted message, offer or link to check."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="The message claiming to be from the Pi team.",
    )


class CheckResponse(BaseModel):
    """One verdict with the reasons in plain language."""

    verdict: str = Field(
        ..., description="'likely real', 'suspicious' or 'likely scam'."
    )
    score: int = Field(..., ge=0, description="Weighted signal score.")
    signals: list[str] = Field(
        default_factory=list,
        description="The signals that fired, in plain language.",
    )
    caveat: str = Field(
        ...,
        description="No check can prove a message is real.",
    )


class PiStatusResponse(BaseModel):
    """Honest Pi integration state."""

    pi_auth: str
    pi_payments: str
    reason: str
    next_steps: list[str]


class PiVerifyRequest(BaseModel):
    """An access token from Pi.authenticate, to be confirmed."""

    access_token: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description=(
            "The access token returned by Pi.authenticate. It is "
            "checked against the Pi Platform API and never stored."
        ),
    )


class PiVerifyResponse(BaseModel):
    """A username the Pi Platform API itself confirmed."""

    uid: str = Field(..., description="App-local user id from Pi.")
    username: str = Field(..., description="Verified Pi username.")
    verified: bool = Field(
        default=True,
        description="True: the Platform API confirmed this user.",
    )
