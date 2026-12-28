"""A fixed, fictional showcase. Never designates an existing family museum as public.

No human memories, photos or recordings are included. Scripted accounts deliberately
disagree. Optional voice samples are synthetic readings, generated only at provisioning.
"""
from uuid import UUID, uuid5

from .models import (Asset, Claim, ClaimSource, Contribution, Exhibit, InterviewQuestion,
                     Invitation, Museum, Story, TranscriptVersion)

VERSION = "fictional-demo-v1"
NAMESPACE = UUID("5ea1e83d-a0bf-4602-a3ef-67db4b5a8432")


def fid(name):
    return str(uuid5(NAMESPACE, VERSION + ":" + name))


MUSEUM_ID = fid("museum")
OWNER_ID = fid("owner")
EXHIBIT_ID = fid("lamp")
STORY_ID = fid("story")
COVER_ID = fid("cover")
SOURCE_IDS = (fid("account-a"), fid("account-b"))
AUDIO_IDS = (fid("voice-a"), fid("voice-b"))
TITLE = "The story of a brass lamp"
CONTEXT = "A fictional brass lamp, imagined for this demonstration. Its people, places and memories are scripted examples, not a real family's history."
SCRIPTS = (
    "In this fictional family story, grandmother Meenakshi bought the brass lamp in Madurai in 1978. The family lights it for Karthigai Deepam.",
    "In another fictional account, the family received the brass lamp in 1982. I do not remember the shop. The purchase year is unresolved.",
)
LABELS = ("Fictional aunt · synthetic voice", "Fictional uncle · synthetic voice")
CLAIMS = (
    ("year-a", "purchase year", "1978", "conflicted", 0),
    ("year-b", "purchase year", "1982", "conflicted", 1),
    ("person", "remembered owner", "Grandmother Meenakshi (fictional)", "reported", 0),
    ("place", "remembered place", "Madurai (fictional account)", "reported", 0),
    ("event", "lit during", "Karthigai Deepam (fictional account)", "reported", 0),
    ("gap", "shop", "not known", "unknown", None),
)
BLOCKS = [
    {"id": fid("block-owner"), "text": "In this fictional account, grandmother Meenakshi bought the lamp in Madurai and the family lights it for Karthigai Deepam.", "claim_ids": [fid("person"), fid("place"), fid("event")], "locked": False},
    {"id": fid("block-conflict"), "text": "The scripted accounts disagree: one recalls 1978, the other 1982. Neither account is selected as correct; the year remains unresolved.", "claim_ids": [fid("year-a"), fid("year-b")], "locked": True},
    {"id": fid("block-gap"), "text": "The shop is not known. A real family could use this gap as a reason to ask another relative.", "claim_ids": [fid("gap")], "locked": False},
]


def blob_key(asset_id, part):
    return f"demo/{VERSION}/{asset_id}/{part}"


def records(media):
    """Exact public text, IDs and source relationships; timestamps are not public content."""
    scope = {"museum_id": MUSEUM_ID, "exhibit_id": EXHIBIT_ID}
    rows = {
        Museum: [{"id": MUSEUM_ID, "owner_id": OWNER_ID, "title": "A fictional family museum"}],
        Exhibit: [{"id": EXHIBIT_ID, "museum_id": MUSEUM_ID, "title": TITLE, "context": CONTEXT, "status": "published", "evidence_revision": 1}],
        Story: [{"id": STORY_ID, **scope, "status": "approved", "revision": 1, "evidence_revision": 1,
                 "blocks": BLOCKS, "quest": None, "source_ids": list(SOURCE_IDS), "model": "scripted-fictional-demo"}],
        InterviewQuestion: [{"id": fid("question"), **scope, "text_en": "What do you remember about the lamp? (Fictional example)",
                            "text_ta": "Fictional example — no interview is open.", "active": False, "revision": 1, "model": "scripted-fictional-demo", "generation_key": fid("question-generation")}],
        Invitation: [], Contribution: [], TranscriptVersion: [], Claim: [], ClaimSource: [], Asset: [],
    }
    for i, source_id in enumerate(SOURCE_IDS):
        inv_id = fid(f"invitation-{i}")
        rows[Invitation].append({"id": inv_id, **scope, "question_id": fid("question"), "recipient_label": LABELS[i],
                                "question_en": "Fictional example — invitation closed.", "question_ta": "Fictional example — invitation closed."})
        rows[Contribution].append({"id": source_id, **scope, "invite_id": inv_id, "language": "en-IN", "state": "submitted",
            "consent_version": "synthetic-script-v1", "original_asset_id": AUDIO_IDS[i] if AUDIO_IDS[i] in media else None,
            "prompt_asset_id": None, "normalized_blob_key": None})
        rows[TranscriptVersion].append({"id": fid(f"transcript-{i}"), **scope, "contribution_id": source_id, "kind": "typed",
                                       "text": SCRIPTS[i], "model": "fictional-script", "accepted": True})
    for key, predicate, value, status, source_index in CLAIMS:
        claim_id = fid(key)
        rows[Claim].append({"id": claim_id, **scope, "story_id": STORY_ID, "subject": "Brass lamp (fictional)",
                           "predicate": predicate, "value": value, "status": status, "conflict_group": "purchase-year" if status == "conflicted" else None})
        if source_index is not None:
            rows[ClaimSource].append({"id": fid("quote-" + key), **scope, "claim_id": claim_id,
                                     "contribution_id": SOURCE_IDS[source_index], "excerpt": SCRIPTS[source_index]})
    for asset_id, parts in media.items():
        cover = asset_id == COVER_ID
        rows[Asset].append({"id": asset_id, **scope, "blob_key": blob_key(asset_id, "original"),
                           "preview_blob_key": blob_key(asset_id, "preview") if cover else None,
                           "mime": "image/png" if cover else "audio/wav", "kind": "cover" if cover else "interview_audio",
                           "source_label": "Generated illustration · fictional object" if cover else "Synthetic speech reading a fictional script",
                           "checksum": parts["original"]["sha256"], "byte_size": parts["original"]["bytes"]})
    return rows
