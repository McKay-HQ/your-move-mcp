"""Map game records to and from documents in the MongoDB games collection."""

from datetime import datetime, time, timezone
from typing import Any

from your_move.model.game_record import GameRecord


class GameDocumentMapper:
    """Convert between GameRecord and its stored document.

    The games collection holds one document per game:

        _id          string    the game ID, a random UUID in hex
        initial_fen  string    the position the game started from
        moves        [string]  the UCI moves played since initial_fen, in order
        resigned     string    "white" or "black" for the side that resigned, or null
        started      date      the day the game started, stored as midnight UTC
        version      int       incremented on every save, to detect a save based on an older version
        updated_at   date      when the game was last written, in UTC
        created_at   date      when the game was created, in UTC; written once and never changed by a save
    """

    @staticmethod
    def to_document(record: GameRecord, updated_at: datetime) -> dict[str, Any]:
        return {
            "_id": record.game_id,
            "initial_fen": record.initial_fen,
            "moves": list(record.moves),
            "resigned": record.resigned,
            "started": datetime.combine(record.started, time(), timezone.utc),
            "version": record.version,
            "updated_at": updated_at,
        }

    @staticmethod
    def to_new_document(record: GameRecord, now: datetime) -> dict[str, Any]:
        """The document for a game being created: as to_document, plus its creation time."""
        return {**GameDocumentMapper.to_document(record, now), "created_at": now}

    @staticmethod
    def to_record(document: dict[str, Any]) -> GameRecord:
        return GameRecord(
            game_id=document["_id"],
            initial_fen=document["initial_fen"],
            moves=tuple(document["moves"]),
            resigned=document["resigned"],
            started=document["started"].date(),
            version=document["version"],
        )
