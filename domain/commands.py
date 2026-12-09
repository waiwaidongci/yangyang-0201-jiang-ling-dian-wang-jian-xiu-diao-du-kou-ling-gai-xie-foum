"江令 · 电网检修调度口令改写操作入口。"
from domain import topology, phrasebook, editions, utterance, clearance

ALL = ("viewer", "operator", "admin")
TEAM = ("operator", "admin")
ADMIN = ("admin",)

OPERATIONS = {
    "retire-station": (topology.retire_station, ADMIN),
    "tag-history": (topology.tag_history, TEAM),
    "phrase-concordance": (phrasebook.concordance, TEAM),
    "phrase-observations": (phrasebook.observation_chain, TEAM),
    "compare-dictionary": (editions.compare, TEAM),
    "dictionary-timeline": (editions.timeline, TEAM),
    "clarify-queue": (utterance.clarification_queue, TEAM),
    "inspect-reference": (clearance.by_reference, TEAM),
    "retract-intent": (clearance.takeback, TEAM),
    'list-station': (topology.inspect, ALL),
    'register-station': (topology.add_station, ADMIN),
    'register-equipment': (topology.add_equipment, ADMIN),
    'tag-isolation': (topology.hold, TEAM),
    'release-isolation': (topology.release, TEAM),
    'record-phrase': (phrasebook.propose, TEAM),
    'review-phrase': (phrasebook.review, ADMIN),
    'retire-phrase': (phrasebook.retire, ADMIN),
    'phrase-inbox': (phrasebook.pending, TEAM),
    'draft-dictionary': (editions.open_draft, TEAM),
    'include-phrase': (editions.attach, TEAM),
    'publish-dictionary': (editions.publish, ADMIN),
    'inspect-edition': (editions.inspect, ALL),
    'transcribe-call': (utterance.rewrite, ALL),
    'call-history': (utterance.history, TEAM),
    'prepare-intent': (clearance.propose, TEAM),
    'sign-intent': (clearance.sign, ADMIN),
    'inspect-intent': (clearance.inspect, TEAM),
    'review-queue': (clearance.review_queue, TEAM),
}

NO_REPLAY = frozenset({
    'tag-history', 'phrase-concordance', 'phrase-observations', 'compare-dictionary',
    'dictionary-timeline', 'clarify-queue', 'inspect-reference',
    'list-station',
    'phrase-inbox',
    'inspect-edition',
    'transcribe-call',
    'call-history',
    'prepare-intent',
    'sign-intent',
    'inspect-intent',
    'review-queue',
})
