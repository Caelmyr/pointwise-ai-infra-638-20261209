from ..stream import MAX_COLS, identifier, integer
from ..numeric import Audit, blocks, combine, fits, project, vector
from .book import Ticket, TicketBook


class Campaign:
    def __init__(self, label, width, limit_q, rows):
        self.label = identifier(label)
        self.width = integer(width, 1, MAX_COLS)
        self.limit = integer(limit_q, 0, 1 << 48)
        self.rows = Audit.parse(rows, self.width)
        self.revision = 0
        self.book = TicketBook()
        self.blocked = False

    @property
    def staged(self):
        return self.book.active

    @property
    def claimed(self):
        return self.book.claimed

    def _current(self):
        return combine((record[1] for record in self.staged.values()), len(self.rows))

    def _offer_input(self, ticket, projected):
        return projected

    def offer(self, ticket, worker, blocks_value):
        name, owner = identifier(ticket), identifier(worker)
        terms = blocks(blocks_value, self.width)
        self.book.check_new(name)
        proposed = Ticket(owner, vector(self.width, terms))
        projected = project(proposed.weights, self.rows)
        quoted = self._offer_input(name, projected)
        issued = not self.blocked and self.book.has_room() and fits(quoted, self.limit)
        if issued:
            self.book.issue(name, (proposed, projected))
        return {'ticket': name, 'issued': issued, 'alone_q': projected, 'revision': self.revision}

    def take(self, ticket, worker):
        name, owner = identifier(ticket), identifier(worker)
        ticket = self.book.take(name, owner, blocked=self.blocked)
        return {'ticket': name, 'worker': owner, 'weights_q': ticket.weights, 'revision': self.revision}

    def refresh(self, rows):
        revised = Audit.parse(rows, self.width)
        projections = revised.project_batch((name,item.weights) for name,(item,_) in self.staged.items())
        updated = {name:(item,projections[name]) for name,(item,_) in self.staged.items()}
        before = combine((column for _, column in updated.values()), len(revised))
        self.rows = revised
        self.book.revise(updated)
        self.revision += 1
        withdrawn = self._settle()
        return {'revision': self.revision, 'before_q': before, 'withdrawn': withdrawn,
                'staged': list(self.staged), 'claimed': sorted(self.claimed), 'blocked': self.blocked}

    def _settle(self):
        return []

    def predict(self):
        return {'revision': self.revision, 'blocked': self.blocked, 'scores_q': None if self.blocked else
                self.rows.name_scores(self._current())}

    def end(self):
        return {'label': self.label, 'revision': self.revision, **self.book.counters(), 'blocked': self.blocked}
