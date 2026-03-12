from __future__ import annotations

import json

from psycopg import sql

from src.models.events import ChunkRecord
from src.utils.config import settings


class VectorRepository:
    def upsert_chunks(self, conn, rows: list[ChunkRecord]) -> int:
        if not rows:
            return 0

        table = sql.Identifier(settings.pgvector_table)
        stmt = sql.SQL(
            """
            INSERT INTO {table}
                (chunk_id, document_id, chunk_index, content, embedding, metadata)
            VALUES
                (%s, %s, %s, %s, %s::vector, %s::jsonb)
            ON CONFLICT (chunk_id)
            DO UPDATE SET
                document_id = EXCLUDED.document_id,
                chunk_index = EXCLUDED.chunk_index,
                content = EXCLUDED.content,
                embedding = EXCLUDED.embedding,
                metadata = EXCLUDED.metadata,
                updated_at = NOW()
            """
        ).format(table=table)

        payload = [
            (
                row.chunk_id,
                row.document_id,
                row.chunk_index,
                row.content,
                str(row.embedding),
                json.dumps(row.metadata),
            )
            for row in rows
        ]

        with conn.cursor() as cur:
            cur.executemany(stmt, payload)
        conn.commit()
        return len(rows)
