-- Span identifiers are scoped to a trace. Make existing rows idempotent under that key.
UPDATE telemetry SET eid = (body->>'trace_id') || ':' || (body->>'span_id')
WHERE kind='traces' AND eid=body->>'span_id';
