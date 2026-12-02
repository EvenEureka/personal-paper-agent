"""Portable stage schemas; OpenAI enforces these at generation time."""
STRING = {'type': 'string'}
STRINGS = {'type': 'array', 'items': STRING}


def object_schema(properties):
    return {'type': 'object', 'properties': properties,
            'required': list(properties), 'additionalProperties': False}


DRAFT = object_schema({
    'abstract': STRING,
    'sections': {'type': 'array', 'items': object_schema({'heading': STRING, 'text': STRING})},
    'questions': STRINGS,
})
SCHEMAS = {
    'outline': object_schema({'sections': STRINGS, 'figure_plan': STRINGS, 'questions': STRINGS}),
    'draft': DRAFT,
    'revise': DRAFT,
    'draft-repair': DRAFT,
    'review': object_schema({
        'summary': STRING,
        'findings': {'type': 'array', 'items': object_schema({
            'severity': {'type': 'string', 'enum': ['error', 'warning', 'manual']},
            'message': STRING,
            'evidence_ids': STRINGS,
        })},
    }),
}

# Peer roles use the same strict provider transport with independent contracts.
from .peer_contracts import PEER_SCHEMAS
SCHEMAS.update(PEER_SCHEMAS)
