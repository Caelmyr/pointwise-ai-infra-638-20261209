"""The issue and ownership record for one inference campaign."""
from dataclasses import dataclass

from ..stream import Bad, MAX_ACTIVE, MAX_ISSUED


@dataclass(frozen=True, slots=True)
class Ticket:
    worker: str
    weights: tuple


class TicketBook:
    def __init__(self, active_limit=MAX_ACTIVE, issue_limit=MAX_ISSUED):
        self.active_limit = active_limit
        self.issue_limit = issue_limit
        self.active = {}
        self.claimed = set()
        self.spent = set()

    def check_new(self, name):
        if name in self.spent:
            raise Bad('spent_ticket')

    def has_room(self):
        return len(self.active) < self.active_limit

    def issue(self, name, record):
        self.check_new(name)
        if len(self.spent) == self.issue_limit:
            raise Bad('ticket_limit')
        self.active[name] = record
        self.spent.add(name)

    def take(self, name, owner, *, blocked):
        record = self.active.get(name)
        if blocked or record is None or record[0].worker != owner:
            raise Bad('no_ticket')
        if name in self.claimed:
            raise Bad('already_taken')
        self.claimed.add(name)
        return record[0]

    def revise(self, projected):
        self.active = projected

    def withdraw(self, names):
        for name in names:
            del self.active[name]

    def counters(self):
        return {'issued': len(self.spent), 'active': len(self.active), 'taken': len(self.claimed)}
